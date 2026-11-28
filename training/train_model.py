"""Train a frozen ImageNet MobileNetV2 and export a reproducible Keras bundle."""

import argparse
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from src.classifier import MANIFEST_FILENAME, MODEL_FILENAME, file_digest
from src.preprocessing import IMAGE_SIZE, decode_image, model_pixels
from training.dataset import ARCHIVE, MAPPINGS, build_manifest, cap_development_cells, split_patients


def datasets(tf, pixels, labels, batch_size, seed=None):
    data = tf.data.Dataset.from_tensor_slices((pixels, labels.astype("float32")[:, None]))
    options = tf.data.Options()
    options.threading.private_threadpool_size = 1
    data = data.with_options(options)
    if seed is not None:
        data = data.shuffle(len(labels), seed=seed, reshuffle_each_iteration=True)
    return data.batch(batch_size).prefetch(1)


def architecture(tf, seed):
    inputs = tf.keras.Input(shape=(*IMAGE_SIZE, 3), dtype="uint8", name="rgb_cell")
    scaled = tf.keras.layers.Rescaling(scale=1.0 / 127.5, offset=-1, name="mobilenet_scaling")(inputs)
    backbone = tf.keras.applications.MobileNetV2(
        input_shape=(*IMAGE_SIZE, 3), include_top=False, weights="imagenet", pooling="avg"
    )
    backbone.trainable = False
    encoder = tf.keras.Model(inputs, backbone(scaled, training=False), name="frozen_mobilenet")
    embeddings = tf.keras.Input((1280,))
    dropped = tf.keras.layers.Dropout(0.25, seed=seed)(embeddings)
    head = tf.keras.Model(embeddings, tf.keras.layers.Dense(1, activation="sigmoid")(dropped),
                          name="cell_classification_head")
    return encoder, head


def read_batch(root, paths):
    return np.stack([model_pixels(decode_image((root / path).read_bytes())) for path in paths])


def cache_features(tf, encoder, root, frame, batch_size, *, augmentation=None):
    paths = frame["path"].tolist()
    frames = []
    for offset in range(0, len(paths), batch_size):
        batch = read_batch(root, paths[offset:offset + batch_size])
        if augmentation is not None:
            batch = tf.cast(tf.clip_by_value(augmentation(batch, training=True), 0, 255), tf.uint8)
        frames.append(encoder(batch, training=False).numpy())
        if offset == 0 or (offset // batch_size + 1) % 32 == 0 or offset + batch_size >= len(paths):
            print(f"Encoded {min(offset + batch_size, len(paths)):,}/{len(paths):,} images", flush=True)
    return np.concatenate(frames)


def train(args):
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf

    if args.threads:
        tf.config.threading.set_intra_op_parallelism_threads(args.threads)
        tf.config.threading.set_inter_op_parallelism_threads(1)
    tf.keras.utils.set_random_seed(args.seed)
    tf.config.experimental.enable_op_determinism()
    args.output.mkdir(parents=True, exist_ok=False)
    frame, audit = build_manifest(args.data_dir)
    frame = cap_development_cells(split_patients(frame, args.seed), args.max_cells_per_patient_class, args.seed)
    frame.to_csv(args.output / "split_manifest.csv", index=False)
    audit["splits"] = {
        name: {"patients": int(group["patient"].nunique()), "images": int(len(group)),
               "class_counts": {str(key): int(value) for key, value in group["label"].value_counts().items()}}
        for name, group in frame.groupby("split")
    }
    audit["inputs_sha256"] = {
        name: file_digest(args.data_dir / name)
        for name in (ARCHIVE, *MAPPINGS.values()) if (args.data_dir / name).is_file()
    }
    print(json.dumps(audit, indent=2), flush=True)
    training = frame.loc[frame["split"].eq("train")]
    validation = frame.loc[frame["split"].eq("validation")]
    encoder, head = architecture(tf, args.seed)
    augmentation = tf.keras.Sequential([
        tf.keras.layers.RandomFlip("horizontal_and_vertical", seed=args.seed),
        tf.keras.layers.RandomRotation(0.08, fill_mode="reflect", seed=args.seed + 1),
    ])
    x_train = cache_features(tf, encoder, args.data_dir, training, args.batch_size, augmentation=augmentation)
    x_validation = cache_features(tf, encoder, args.data_dir, validation, args.batch_size)
    train_data = datasets(tf, x_train, training["label"].to_numpy(), args.batch_size, args.seed)
    val_data = datasets(tf, x_validation, validation["label"].to_numpy(), args.batch_size)
    best = args.output / "best_head.weights.h5"
    head.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss="binary_crossentropy", metrics=["accuracy"])
    history = head.fit(train_data, validation_data=val_data, epochs=args.epochs, verbose=2, callbacks=[
        tf.keras.callbacks.ModelCheckpoint(best, monitor="val_loss", save_best_only=True, save_weights_only=True),
        tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=5),
        tf.keras.callbacks.ReduceLROnPlateau(monitor="val_loss", patience=2, factor=0.5, min_lr=1e-6),
    ])
    head.load_weights(best)
    model = tf.keras.Model(encoder.input, head(encoder.output), name="MalariaGuard_MY")
    model.save(args.output / MODEL_FILENAME)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "threshold": 0.5,
        "threshold_policy": "Prespecified before training and held-out evaluation.",
        "class_order": ["Uninfected", "Parasitized"],
        "model_sha256": file_digest(args.output / MODEL_FILENAME),
        "split_sha256": file_digest(args.output / "split_manifest.csv"),
        "seed": args.seed,
        "max_cells_per_patient_class_train_validation": args.max_cells_per_patient_class,
        "batch_size": args.batch_size,
        "epochs_requested": args.epochs,
        "best_epoch": int(np.argmin(history.history["val_loss"]) + 1),
        "python": platform.python_version(),
        "tensorflow": tf.__version__,
        "keras": tf.keras.__version__,
        "audit": audit,
    }
    (args.output / "history.json").write_text(json.dumps(history.history, indent=2) + "\n", encoding="utf-8")
    (args.output / MANIFEST_FILENAME).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("Choose a positive integer.")
    return number


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/raw/nih"))
    parser.add_argument("--output", type=Path, default=Path("models/runs/full"))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--epochs", type=positive, default=25)
    parser.add_argument("--batch-size", type=positive, default=32)
    parser.add_argument("--threads", type=int, default=0)
    parser.add_argument("--max-cells-per-patient-class", type=int, default=0,
                        help="Limit training and validation per patient and class. Zero uses all.")
    arguments = parser.parse_args()
    if min(arguments.max_cells_per_patient_class, arguments.threads) < 0:
        parser.error("The cell and thread limits must be nonnegative.")
    train(arguments)
