# Vehicle Service

Servico responsavel por capturar imagem, consultar o Recognition Service e publicar eventos do estacionamento.

## Arquitetura

- `domain/`: modelo de dominio (`ParkingMonitor`, `SpotState`, `RecognitionGateway`)
- `application/`: casos de uso de orquestracao (`ProcessCaptureCycle`, `PublishParkingEvents`)
- `infrastructure/`: adaptadores tecnicos (camera, cliente HTTP de reconhecimento e notificacao)
- `api/`: endpoints FastAPI para operacao do ciclo de captura

## Executar local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8000
```

## Variaveis de ambiente

- `VEHICLE_CAMERA_RESOLUTION_WIDTH` (default: `4608`)
- `VEHICLE_CAMERA_RESOLUTION_HEIGHT` (default: `2592`)
- `VEHICLE_CAPTURE_INTERVAL_SECONDS` (default: `5`)
- `VEHICLE_RECOGNITION_SERVICE_BASE_URL` (default: `http://localhost:9000`)
- `VEHICLE_RECOGNITION_REQUEST_TIMEOUT_SECONDS` (default: `8`)
- `VEHICLE_API_BASE_URL` (default: `http://localhost:8000`)
- `VEHICLE_API_TIMEOUT_SECONDS` (default: `10`)

## Endpoints

- `GET /health`
- `POST /vehicle/capture-cycle`
