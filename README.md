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

Modo continuo (monitor em loop):

```bash
source .venv/bin/activate
python -c "from main import run_monitor_forever; run_monitor_forever()"
```

Health check:

```bash
curl http://127.0.0.1:8000/health
```

## Subir como servico no Raspberry

Crie arquivo de ambiente:

```bash
sudo mkdir -p /etc/vehicle
sudo tee /etc/vehicle/vehicle.env >/dev/null <<'EOF'
VEHICLE_CAMERA_RESOLUTION_WIDTH=4608
VEHICLE_CAMERA_RESOLUTION_HEIGHT=2592
VEHICLE_CAPTURE_INTERVAL_SECONDS=5
VEHICLE_SPOT_A={"x":1350,"y":315,"width":2790,"height":2277}
VEHICLE_SPOT_B_ENABLED=false
VEHICLE_API_BASE_URL=http://IP_DA_API:8000
VEHICLE_API_TIMEOUT_SECONDS=10
VEHICLE_RECOGNITION_SERVICE_BASE_URL=http://IP_DO_RECOGNITION:9000
VEHICLE_RECOGNITION_REQUEST_TIMEOUT_SECONDS=8
VEHICLE_TRANSIT_CONFIRMATION_CYCLES=2
VEHICLE_RECOGNITION_HEARTBEAT_ENABLED=true
VEHICLE_RECOGNITION_LOG_LEVEL=INFO
EOF
```

Crie o unit file:

```bash
sudo tee /etc/systemd/system/vehicle.service >/dev/null <<'EOF'
[Unit]
Description=Vehicle Monitor
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=SEU_USUARIO_RASPBERRY
WorkingDirectory=/home/SEU_USUARIO_RASPBERRY/vehicle-service
EnvironmentFile=-/etc/vehicle/vehicle.env
ExecStart=/home/SEU_USUARIO_RASPBERRY/vehicle-service/.venv/bin/python -c "from main import run_monitor_forever; run_monitor_forever()"
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
```

Ative e valide:

```bash
sudo systemctl daemon-reload
sudo systemctl enable vehicle.service
sudo systemctl restart vehicle.service
systemctl status vehicle.service --no-pager -l
journalctl -u vehicle.service -f
```

## Integracao com Recognition no WSL

Se o `recognition` estiver rodando no WSL da maquina Windows, use no Raspberry:

```bash
VEHICLE_RECOGNITION_SERVICE_BASE_URL=http://192.168.15.11:9000
```

No Raspberry, valide conectividade:

```bash
curl http://192.168.15.11:9000/health
```

Se retornar timeout/connection refused:

1. confirme `recognition.service` ativo no WSL;
2. confirme listener em `0.0.0.0:9000`;
3. configure `netsh interface portproxy` no Windows;
4. libere firewall TCP 9000 no Windows.

## Troubleshooting rapido

- `status=203/EXEC` no `vehicle.service`: caminho do `ExecStart` errado ou `.venv` inexistente.
- `status=217/USER`: usuario invalido no unit file.
- `Connection refused` para `localhost:9000`: URL errada no Raspberry; use IP do host Windows/WSL.
- processo sobe e cai com sucesso imediato: `python main.py` nao entra no loop; use `run_monitor_forever()`.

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
