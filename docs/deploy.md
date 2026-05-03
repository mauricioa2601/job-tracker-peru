# Guia de Despliegue a Produccion

## Opcion 1: AWS EC2 (Recomendado - mas economico)

### Requisitos
- Instancia EC2: t3.medium (2 vCPU, 4GB RAM) minimo
- Amazon Linux 2023 o Ubuntu 22.04
- Security group: puerto 22 (SSH), 5432 (solo interno)

### Pasos

```bash
# 1. Conectar a la instancia
ssh -i tu-key.pem ec2-user@<tu-ip>

# 2. Instalar Docker
sudo yum update -y
sudo yum install -y docker
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -aG docker ec2-user

# 3. Instalar Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# 4. Clonar el repo
git clone https://github.com/mauricioa2601/job-tracker-peru.git
cd job-tracker-peru

# 5. Configurar variables
cp .env.example .env
# Editar .env con tu DB password

# 6. Build y deploy
make docker-build
make docker-run

# 7. Ver logs
make docker-logs
```

### Costo estimado
- t3.medium: ~$30/mes
- EBS 20GB: ~$2/mes
- **Total: ~$32/mes**

---

## Opcion 2: AWS ECS Fargate (Serverless)

### Pasos

```bash
# 1. Crear ECR repo
aws ecr create-repository --repository-name job-tracker-peru

# 2. Login y push de imagen
aws ecr get-login-password | docker login --username AWS --password-stdin <account>.dkr.ecr.<region>.amazonaws.com
docker build -t job-tracker-peru .
docker tag job-tracker-peru:latest <account>.dkr.ecr.<region>.amazonaws.com/job-tracker-peru:latest
docker push <account>.dkr.ecr.<region>.amazonaws.com/job-tracker-peru:latest

# 3. Crear cluster y servicio en ECS Console
# - Launch type: Fargate
# - CPU: 2 vCPU, Memory: 4GB
# - Task definition: usa la imagen de ECR
# - Schedule: EventBridge rule cada lunes 9am
```

### Costo estimado
- Fargate run: ~$0.04/hora
- 1 run/semana x 1 hora: ~$0.16/semana
- **Total: ~$0.64/mes**

---

## Opcion 3: GCP Cloud Run (Serverless)

### Pasos

```bash
# 1. Instalar gcloud CLI
# https://cloud.google.com/sdk/docs/install

# 2. Configurar proyecto
gcloud config set project tu-proyecto
gcloud services enable run.googleapis.com

# 3. Build y deploy
gcloud builds submit --tag gcr.io/tu-proyecto/job-tracker-peru
gcloud run deploy job-tracker \
  --image gcr.io/tu-proyecto/job-tracker-peru \
  --platform managed \
  --memory 2Gi \
  --cpu 2 \
  --timeout 900

# 4. Crear Cloud Scheduler
gcloud scheduler jobs create http job-tracker-weekly \
  --schedule "0 9 * * 1" \
  --uri https://job-tracker-<id>.run.app \
  --http-method GET
```

### Costo estimado
- Cloud Run: ~$0.00024/GB-seg
- 1 run/semana x 10 min: ~$0.01/semana
- **Total: ~$0.04/mes**

---

## Opcion 4: Railway.app (mas facil)

1. Conectar repo de GitHub
2. Railway detecta Dockerfile automaticamente
3. Agregar variable de entorno `DATABASE_URL`
4. Deploy automatico en cada push

### Costo estimado
- **Total: ~$5/mes** (plan Hobby)

---

## Configuracion de PostgreSQL

```bash
# En el servidor:
sudo apt install postgresql
sudo -u postgres psql

CREATE DATABASE job_tracker;
CREATE USER jobtracker WITH PASSWORD 'tu_password';
GRANT ALL PRIVILEGES ON DATABASE job_tracker TO jobtracker;

# En .env:
DATABASE_URL=postgresql://jobtracker:tu_password@localhost:5432/job_tracker
```

## Configuracion de LinkedIn (una sola vez)

Para habilitar scraping de LinkedIn, necesitas guardar cookies:

```bash
# Localmente (con GUI):
python src/scrapers/linkedin_login.py

# Luego copiar data/linkedin_cookies.json al servidor
scp data/linkedin_cookies.json ec2-user@<ip>:~/job-tracker-peru/data/
```
