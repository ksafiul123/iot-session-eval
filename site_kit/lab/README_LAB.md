# Isolated VirtualBox lab (8 GB laptop)

## RAM plan
| Machine | OS | RAM |
|---|---|---|
| Host (kit + dashboard) | your Ubuntu | keeps ~4 GB |
| server | Ubuntu Server 24.04 (minimal) | 768 MB |
| client1, client2 | Ubuntu Server 24.04 (minimal) | 512 MB each |
| attacker | your course's authorised pentest image | 1 GB |
Tip: install one client, then **Clone** it (Full clone, *Generate new MAC addresses*) for client2.

## Network (host-only = isolated, no internet)
1. VirtualBox -> File -> Tools -> Network Manager -> Host-only Networks -> Create -> `vboxnet0`, IPv4 192.168.56.1/24, DHCP **on**.
2. Every VM: Settings -> Network -> Adapter 1 = **Host-only Adapter `vboxnet0`**, Advanced -> Promiscuous Mode = **Allow All**.
3. Installing packages: temporarily add Adapter 2 = NAT, install, then **remove the NAT adapter**. The attacker VM must never have NAT during tests.
4. Write down each VM's IP: `ip -4 addr` inside the VM (e.g. server 192.168.56.10).

## Step 0: can the host see VM-to-VM traffic? (must check)
Host: `sudo tcpdump -i vboxnet0 -n host <client1_ip> and host <server_ip>`
client1: `ping -c 5 <server_ip>`
- Pings appear on the host -> capture on `vboxnet0`. Done.
- Nothing appears -> fallback: run the kit capture on the server VM interface instead (or make the host the server).
  Tell Claude which case you got.

## Server VM (once)
`bash server_setup.sh` (with temporary NAT), then remove NAT.  Check from client: `curl -s <server_ip>/news.html | head -c 50`

## Session (example: 15 min)
Terminal A (host): `sudo tcpdump -i vboxnet0 -w lab_$(date +%Y%m%d_%H%M).pcap`      # raw pcap, keeps the dataset reproducible
Terminal B (host): `sudo <venv>/bin/python kit_cli.py run --iface vboxnet0`          # live scoring
Terminal C (host): `python -m streamlit run dashboard.py`
client1 / client2: `python3 benign_traffic.py --server <server_ip> --minutes 15 --mqtt --seed 1` (seed 2 on client2)
Dashboard:
1. Capture & Label -> Start BASELINE (2-5 min of only benign traffic) -> Stop.
2. Capture & Label -> attacker IP + attack type label -> Start PENTEST -> run the authorised test from the attacker VM
   (tools/steps from your course lab manual, against the server VM only) -> Stop. Repeat for each attack type.
3. Live page: watch alerts during step 2 (this is the "is it detected?" check, BEFORE any adaptation).
4. Adapt -> Run adaptation -> Activate if it passes the guard. Repeat a new pentest window to see the adapted model live.
5. Capture & Label -> Build labelled dataset  (or `python kit_cli.py dataset --out lab_dataset.csv`).

## Dataset columns
57 Tier 1 features + `label` (0 baseline, 1 attacker-IP flow in a pentest window, -1 other flow in a pentest window)
+ `window_id`, `window_kind`, `attack_note`, `first_seen_ms`, `last_seen_ms`, `protocol`, `src_ip`, `dst_ip`, `src_port`, `dst_port`.
Use `--no-ips` for a copy without addresses.

## Rules
Only inside this isolated host-only network, only against the lab server VM, only with your instructor's permission.
