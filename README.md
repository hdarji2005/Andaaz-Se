# Andaaz Se

**Preserving recipes, one voice note at a time.**

Andaaz Se turns spoken Gujarati and Hindi family recipes into editable recipe cards while preserving original wording and distinguishing explicit quantities from uncertain information.

This repository is being built as a serverless MVP with a React/Vite frontend, FastAPI Lambda backend, S3 audio uploads, asynchronous Amazon Transcribe, Strands Agents with Amazon Bedrock, and DynamoDB persistence. See the project documentation as implementation lands.

## Local development

Prerequisites: Python 3.11+, Node.js 20+, and npm.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

AWS integrations require your own development AWS credentials, configured service permissions, Bedrock model access, and Transcribe language support in the selected region. Never put AWS credentials in frontend environment variables. Review the infrastructure and AWS costs before deploying. Public deployment requires real user authentication; an anonymous browser identifier is not an authentication mechanism.

## Status

Deployment and live AWS integration are not performed automatically. Check the branch history and `docs/` for the latest implementation and setup guidance.
