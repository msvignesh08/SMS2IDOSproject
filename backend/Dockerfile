FROM public.ecr.aws/lambda/python:3.11

# Build from the repository root so the API and the separately hosted SPA
# are both available to FastAPI's existing static-file mount.
COPY backend/requirements.txt ${LAMBDA_TASK_ROOT}/requirements.txt
RUN pip install --no-cache-dir -r ${LAMBDA_TASK_ROOT}/requirements.txt

COPY backend/app ${LAMBDA_TASK_ROOT}/app
COPY frontend ${LAMBDA_TASK_ROOT}/frontend

ENV SMS2_FRONTEND_DIR=/var/task/frontend

CMD ["app.lambda_handler.handler"]
