# GitHub and Streamlit Community Cloud

## Prepare a GitHub repository

1. Extract the project ZIP and open its `MalariaGuard-MY` folder. Install Git for Windows if needed. Run the commands below from PowerShell in that folder. [Git for Windows](https://gitforwindows.org/)
2. Create an empty GitHub repository called `MalariaGuard-MY` under your account. Choose who should be able to view it and skip the GitHub checkbox that creates another README.
3. Initialise and push the local source. Replace `YOUR-GITHUB-NAME` in the URL with your own GitHub username.

```powershell
git init -b main
git add .
git commit -m "Add MalariaGuard MY research prototype"
git remote add origin https://github.com/YOUR-GITHUB-NAME/MalariaGuard-MY.git
git push -u origin main
```

If the checkout already has an `origin`, check it with `git remote -v` before setting a new URL. Git will prompt for your account’s authentication if needed. The repository ignores `data/raw/`, model runs and evaluation images or files containing cell names. Keep those local. The default source-only commit includes the aggregate evaluation report. The AI page displays a model-unavailable notice until the weight and manifest pair is installed.

## Deploy on Streamlit Community Cloud

1. Sign in to Streamlit Community Cloud and connect the GitHub account that owns the repository. [Connect GitHub](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account)
2. Select **Create app** and choose the GitHub deployment option. Enter your repository, branch `main` and main file path `app.py`.
3. Open **Advanced settings**, select **Python 3.12**, and deploy. Community Cloud installs the pinned packages from `requirements.txt`. [Deploy an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
4. Open the deployed app, verify the pages and filters, and confirm the intended access settings. If the app is shared, ask testers to use de-identified authorised examples because the browser sends uploads to the Streamlit server.

If you decide to provide model inference from the hosted app, verify that you can redistribute your model bundle first. Then commit a matching model and manifest to the branch being deployed.

```powershell
git add -f models/malariaguard.keras models/manifest.json
git commit -m "Add reviewed model bundle"
git push
```

Community Cloud deployment requires the portfolio owner’s GitHub and Streamlit accounts. Local setup and verification used Linux and Python 3.12. The Windows and Community Cloud instructions target the corresponding pinned Python packages.
