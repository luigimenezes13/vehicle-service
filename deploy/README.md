# Deploy do vehicle-service na Pi

Esta pasta contém os artefatos para subir o stream RTSP/HLS e o heartbeat no Raspberry Pi (`lprhost`, 192.168.15.137).

## Pré-requisitos

- Pi rodando Raspberry Pi OS Bookworm 64-bit
- `picamera2` instalado (já vem com a imagem padrão; conferir `python3 -c "import picamera2"`)
- `av` (PyAV) instalado no venv do `vehicle-service`: `pip install av>=12.0.0`
- Câmera registrada no parking-manager → `POST /parking-lots/<lotId>/cameras` devolve o UUID
- Porta 8888/tcp liberada no firewall da LAN

## Instalação (executar do Mac/dev)

```bash
# 1. Copiar artefatos pra Pi
scp -r vehicle-service/ luigibmenezes@lprhost:/home/luigibmenezes/

# 2. Editar o .env com o cameraId recém-criado
ssh luigibmenezes@lprhost "sudo install -d /etc/vehicle-service && \
  sudo install -m 0640 -o root -g root /home/luigibmenezes/vehicle-service/deploy/vehicle-service.env.example /etc/vehicle-service/vehicle-service.env && \
  sudo nano /etc/vehicle-service/vehicle-service.env"

# 3. Rodar o instalador (baixa MediaMTX, copia configs, habilita services)
ssh luigibmenezes@lprhost "sudo bash /home/luigibmenezes/vehicle-service/deploy/install-mediamtx-pi.sh"
```

## Verificação

```bash
# Healthcheck do vehicle-service (rota local)
curl http://lprhost:8000/health

# HLS funcionando?
curl -I http://lprhost:8888/cam-default/index.m3u8

# Heartbeat chegando no parking-manager?
curl http://192.168.15.143:3000/cameras/<cameraId>
# status deve estar ONLINE com lastSeenAt < 30s atrás
```

## Diagnóstico

```bash
# Logs em tempo real
ssh luigibmenezes@lprhost "journalctl -u mediamtx -u vehicle -f"

# Se vehicle.service crashar com 'cannot allocate camera':
#   - MediaMTX está usando rpiCamera direto? (não deveria — usamos publisher)
#   - Outro processo tem posse do device?
ssh luigibmenezes@lprhost "lsof /dev/video0 2>/dev/null; sudo systemctl restart vehicle mediamtx"
```

## Rollback

Para voltar à versão sem stream, desabilite `VEHICLE_STREAM_ENABLED=false` e reinicie:

```bash
ssh luigibmenezes@lprhost "sudo systemctl restart vehicle"
```

MediaMTX continua rodando mas sem source — não causa problema.
