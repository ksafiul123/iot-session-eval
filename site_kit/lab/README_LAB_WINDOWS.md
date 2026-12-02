# Isolated VirtualBox lab on a WINDOWS laptop (16 GB RAM)

The kit itself runs inside a Linux **sensor VM** (it is already tested on Ubuntu), so nothing has to be ported to Windows.
All lab VMs sit on a VirtualBox **Internal Network** called `iotlab`: VMs can talk to each other, but not to Windows,
your Wi-Fi or the internet.

## 0. Before you start (Windows)
1. Task Manager -> Performance -> CPU -> "Virtualization: **Enabled**". If Disabled, turn on Intel VT-x / AMD-V in BIOS.
2. Install VirtualBox for **Windows hosts** from virtualbox.org (default options). The Extension Pack is not needed.
3. Download ISOs: **Ubuntu Server 24.04 LTS** (server + clients) and **Ubuntu Desktop 24.04 LTS** (sensor).
   The attacker VM uses the image your course/instructor provides.

## 1. RAM / disk plan (16 GB)
| VM | ISO | RAM | CPU | Disk | Adapter 1 | Adapter 2 |
|---|---|---|---|---|---|---|
| sensor | Ubuntu Desktop 24.04 | 4096 MB | 2 | 30 GB | Internal `iotlab`, Promiscuous **Allow VMs** | NAT (internet for installs) |
| server | Ubuntu Server 24.04 | 1024 MB | 1 | 10 GB | Internal `iotlab` | NAT only during setup |
| client1 | Ubuntu Server 24.04 | 768 MB | 1 | 10 GB | Internal `iotlab` | NAT only during setup |
| client2 | clone of client1 | 768 MB | 1 | — | Internal `iotlab` | — |
| attacker | course image | 2048 MB | 1-2 | per image | Internal `iotlab` **only** | **none, ever** |
Windows keeps ~6 GB. If it feels slow, give the sensor 3 GB.

## 2. DHCP for the internal network (once)
Open **Command Prompt** (cmd) and run:
```
"C:\Program Files\Oracle\VirtualBox\VBoxManage.exe" dhcpserver add --network=iotlab --server-ip=10.10.10.1 --netmask=255.255.255.0 --lower-ip=10.10.10.100 --upper-ip=10.10.10.200 --enable
```
Every VM on `iotlab` then gets an address 10.10.10.100-200. Note each VM's IP with `ip -4 addr` inside the VM.

## 3. Create a VM (repeat per row of the table)
VirtualBox -> New -> name, ISO, type Linux/Ubuntu 64-bit, tick "Skip Unattended Installation" -> RAM/CPU/disk from the table.
Then Settings -> Network:
- Adapter 1: Enable, Attached to **Internal Network**, Name **iotlab**; Advanced -> Promiscuous Mode (sensor: **Allow VMs**, others: Deny).
- Adapter 2 (sensor/server/client1 during setup): Enable, **NAT**.
Start -> install Ubuntu (defaults; on Server tick "Install OpenSSH server"; username e.g. `lab`).

## 4. Sensor VM (Ubuntu Desktop): install the kit
In the sensor's Firefox, download `site_kit_v0.3.x.zip` (from this chat) and the files in Google Drive
`IoT_Dataset/cache/site_kit_assets/` (forest/mlp .joblib + .json + reference .npz). Then in a terminal:
```
sudo apt update && sudo apt install -y python3-venv python3-pip tcpdump unzip
cd ~/Downloads && unzip site_kit_v0.3*.zip && cd kit && mv ~/Downloads/*.joblib ~/Downloads/*_seed42.json ~/Downloads/*.npz .
python3 -m venv .venv && source .venv/bin/activate
pip install scikit-learn==<version in the .json> numpy pandas pyarrow joblib nfstream streamlit
python tests/test_kit.py
python kit_cli.py init --forest forest_unseen_capture_seed42.joblib --forest-json forest_unseen_capture_seed42.json \
  --mlp mlp_unseen_capture_seed42.joblib --mlp-json mlp_unseen_capture_seed42.json --reference reference_gicap_unseen_train_60k.npz
ip -4 addr        # find the iotlab interface (10.10.10.x), e.g. enp0s3. The NAT one is 10.0.x.x
```
Share the lab scripts with the other VMs over the internal network:
```
cd ~/Downloads/kit/lab && python3 -m http.server 8000     # keep open while setting up server/clients
```

## 5. Server VM
With Adapter 2 = NAT still on:
```
curl -O http://<sensor_ip>:8000/server_setup.sh && bash server_setup.sh
```
Then power off -> Settings -> Network -> **untick Adapter 2** -> start again. Check from a client later:
`curl -s http://<server_ip>/news.html | head -c 60`

## 6. Client VMs
client1 with NAT on: `sudo apt update && sudo apt install -y mosquitto-clients python3`
`curl -O http://<sensor_ip>:8000/benign_traffic.py`
Power off -> untick Adapter 2 -> **Clone** (Full clone, *Generate new MAC addresses for all network adapters*) -> client2.

## 7. Step 0: can the sensor see VM-to-VM traffic? (must pass)
sensor: `sudo tcpdump -i enp0s3 -n icmp`     client1: `ping -c 5 <server_ip>`
Pings from client1 to the server must appear on the sensor. If not: check Adapter 1 of the sensor is `iotlab` with
Promiscuous **Allow VMs** (power the VM off before changing it).

## 8. Attacker VM
Import/install the course image, Adapter 1 = Internal `iotlab`, **no NAT adapter**. Note its IP.

## 9. Session (sensor VM, three terminals + browser)
```
T1: sudo tcpdump -i enp0s3 -w ~/lab_$(date +%Y%m%d_%H%M).pcap
T2: cd ~/Downloads/kit && sudo .venv/bin/python kit_cli.py run --iface enp0s3
T3: cd ~/Downloads/kit && source .venv/bin/activate && python -m streamlit run dashboard.py   (opens Firefox)
client1: python3 benign_traffic.py --server <server_ip> --minutes 20 --mqtt --seed 1
client2: python3 benign_traffic.py --server <server_ip> --minutes 20 --mqtt --seed 2
```
Dashboard: BASELINE window (2-5 min, benign only) -> PENTEST window (attacker IP + attack type label; run the authorised
test from your course lab manual against the server VM only) -> watch Live -> Adapt -> Activate -> another PENTEST
window to see the adapted model -> Capture & Label -> Build labelled dataset (`kit_data/lab_dataset.csv`).

## 10. Rules
Isolated internal network only, target = lab server VM only, instructor's permission. Snapshot each VM after setup
(Machine -> Take Snapshot) so you can reset quickly.
