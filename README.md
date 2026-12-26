# SaaS processing platform

This project uses PostgreSQL for job metadata and MinIO for all user supplied and generated content. Kafka has been removed. PostgreSQL also acts as a small durable work queue: workers atomically claim `QUEUED` rows with `FOR UPDATE SKIP LOCKED`, so multiple replicas can process jobs without claiming the same row. Kubernetes is the deployment and scaling layer.

```mermaid
flowchart LR
  Browser[React frontend] -->|multipart input| API[Spring Boot API]
  API -->|input object| S3[(MinIO: saas-objects)]
  API -->|job metadata + object key| DB[(PostgreSQL)]
  DB -->|claim queued job| W[Processing worker deployments]
  W -->|read input object| S3
  W -->|write output object| S3
  W -->|status + output key| DB
  Browser -->|poll status / download| API
```

## Data model and extension points

`jobs` stores the user ID, job type, status, creation time, input object key, input filename, input content type, output object location and content type, and failure message. File bytes never go into PostgreSQL. Multipart uploads stream from the API into MinIO, so adding large video inputs does not require buffering their contents in the API heap. Text submitted through the JSON job endpoint is encoded as a `text/plain` input object, just like a text file upload.

The upload endpoint accepts arbitrary multipart files and records their content type; the current UI and TXT-to-PDF worker use text files. To add document, image, or video processing, add a worker that claims its own `job_type`, reads `input_location` from MinIO, and writes its output under `outputs/<jobId>/`. Keep large payloads out of PostgreSQL. A future video compression worker can use the same contract without changing storage or queueing.

## Run locally with Docker Compose

Prerequisites: Docker Compose, Java 17+, Maven, Node.js, and npm.

```bash
mvn -B package
docker compose up -d --build
cd frontend
npm install
VITE_API_URL=http://localhost:8080 npm run dev
```

Open <http://localhost:5173>. PostgreSQL is available at `localhost:5432`, MinIO at `localhost:9000` and its console at `localhost:9001` (local credentials `minioadmin` / `minioadmin`), the API at `localhost:8080`, and the ad simulator at `localhost:8090`.

Submit a text file from the UI, or use the API:

```bash
curl -X POST http://localhost:8080/api/jobs/upload \
  -F 'userId=user-123' -F 'jobType=TXT_TO_PDF' -F 'file=@notes.txt'
```

For plain text clients:

```bash
curl -X POST http://localhost:8080/api/jobs \
  -H 'Content-Type: application/json' \
  -d '{"userId":"user-123","inputText":"Create a PDF","jobType":"TXT_TO_PDF"}'
```

Both requests return a `jobId`. Poll `GET /api/jobs/{jobId}` until status is `COMPLETED`, then request `GET /api/jobs/{jobId}/download` and follow its `url`.

## Kubernetes

`k8s/stack.yaml` contains PostgreSQL and MinIO persistent claims plus deployments/services for the API, TXT-to-PDF worker, barcode worker, and ad simulator. Build and load the three local images into your cluster before applying it:

```bash
docker build -t saas-api:local .
docker build -t saas-txttopdf:local ./txttopdf
docker build -t saas-barcodegen:local ./barcodegen
docker build -t saas-ad-server:local ./ad-server
kubectl apply -f k8s/stack.yaml
kubectl port-forward service/api 8080:8080
```

For a local cluster, use its image-load command (for example `kind load docker-image ...` or `minikube image load ...`) after building. The manifest uses development credentials and `ReadWriteOnce` claims; set production credentials and storage classes to match your cluster. Scale workers independently, for example `kubectl scale deployment/txttopdf --replicas=3`. `SKIP LOCKED` makes parallel replicas safe.

## Notes

- Compose and Kubernetes use one MinIO bucket, `saas-objects`, with `input/` and `outputs/` key prefixes. This keeps MIME types and file formats flexible without provisioning buckets for every new service.
- Database schema is currently managed by Hibernate (`ddl-auto: update`). For an existing database created by the previous version, migrate it before starting workers:

  ```bash
  docker compose up -d postgres minio
  docker compose exec -T postgres psql -U saas_user -d saas_db < db/migrations/legacy-schema.sql
  pip install minio psycopg2-binary
  DB_HOST=localhost MINIO_ENDPOINT=localhost:9000 python3 db/migrations/migrate_legacy_jobs.py
  docker compose up -d --build
  ```

  The script moves legacy text inputs and output objects into `saas-objects`, clears the legacy `input_text` payload, and updates object metadata. Adjust `DB_*` and `MINIO_*` variables if the local credentials differ. Fresh local volumes create the new schema automatically.
- The ad simulator remains a separate service. The video compression microservice is intentionally not included yet; its worker can be added later using the same PostgreSQL and MinIO contract.
