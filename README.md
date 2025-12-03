# Career Personality Analyzer - Hackathon Project

This repository contains everything needed to run the **Career Personality Analyzer** feature:
- Streamlit frontend (`app.py`)
- AWS Lambda backend (`lambda_function.py`) that calls Rekognition and Bedrock (with OpenAI fallback)
- CloudFormation template to create S3, Lambda, IAM role, and API Gateway
- `requirements.txt`

## Quickstart (minimal steps)

### 1) Prepare AWS
- Create AWS account and an IAM user with sufficient permissions.
- Install and configure AWS CLI:
```bash
aws configure
```

### 2) Create S3 bucket for deployment (optional if using SAM)
```bash
aws s3 mb s3://my-deployment-bucket-<yourid>
```

### 3) Package Lambda
Zip the lambda file:
```bash
zip lambda_package.zip lambda_function.py
aws s3 cp lambda_package.zip s3://my-deployment-bucket-<yourid>/lambda_package.zip
```

### 4) Deploy CloudFormation
Use the provided `cloudformation.yaml`. Fill parameters:
- DeploymentBucket: your deployment bucket name
- DeploymentKey: lambda_package.zip
- BedrockModelId: (e.g., amazon.j1.large)

Then deploy via CloudFormation console or AWS CLI:
```bash
aws cloudformation create-stack --stack-name career-analyzer --template-body file://cloudformation.yaml --parameters ParameterKey=DeploymentBucket,ParameterValue=my-deployment-bucket-<yourid> ParameterKey=DeploymentKey,ParameterValue=lambda_package.zip --capabilities CAPABILITY_NAMED_IAM
```

After stack creation, note the `ApiEndpoint` output and set it in `app.py` as `API_URL`.

### 5) Run Streamlit locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

### 6) Notes on Bedrock & Fallback
- Bedrock access may require approval. If you don't have access, set `OPENAI_API_KEY` in Lambda env vars and the code will fallback to OpenAI.
- Ensure Lambda role has `rekognition:DetectFaces`, `s3:PutObject` (if used), `bedrock:InvokeModel`, and CloudWatch log permissions.

## Files
- app.py: Streamlit frontend
- lambda_function.py: AWS Lambda backend
- cloudformation.yaml: infra template
- requirements.txt: Python dependencies

## Ethical & Safety
- We only use Rekognition to derive emotions (no age/gender inference).
- Add a consent checkbox in frontend before uploading images.
- Provide delete functionality for stored selfies if you enable S3 storage.

If you want, I can also generate:
- SAM template and exact `sam build` / `sam deploy --guided` commands
- A PPTX file with the slides content
- A zipped artifact ready for direct upload to CloudFormation (I can create it now)
