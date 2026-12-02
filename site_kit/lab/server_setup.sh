#!/usr/bin/env bash
# Run ONCE on the SERVER VM while it temporarily has a NAT adapter (internet), then remove the NAT adapter.
set -e
sudo apt-get update && sudo apt-get install -y nginx mosquitto mosquitto-clients
sudo mkdir -p /var/www/html/img /var/www/html/data
for p in index news products about; do echo "<html><body><h1>$p</h1>$(head -c 3000 /dev/urandom | base64)</body></html>" | sudo tee /var/www/html/$p.html >/dev/null; done
sudo head -c 200000 /dev/urandom | sudo tee /var/www/html/img/a.jpg >/dev/null
sudo head -c 500000 /dev/urandom | sudo tee /var/www/html/img/b.jpg >/dev/null
echo '{"ok": true, "items": [1,2,3]}' | sudo tee /var/www/html/data/small.json >/dev/null
sudo head -c 2000000 /dev/urandom | sudo tee /var/www/html/data/big.bin >/dev/null
printf "listener 1883 0.0.0.0\nallow_anonymous true\n" | sudo tee /etc/mosquitto/conf.d/lab.conf >/dev/null   # lab only, isolated network
sudo systemctl restart nginx mosquitto && echo "server ready"
