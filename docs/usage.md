# Usage

## Command-line options

| Option | Mode | `config.yaml` key | Default | Description |
|---|---|---|---|---|
| `-c`, `--config` | all | | `config.yaml` | Configuration file |
| `-d`, `--debug` | all | | off | Debug logging, including every HTTP request |
| `-o`, `--output` | managed, stand-alone | `output` | `./output` | Output directory |
| `-r`, `--retention` | managed, stand-alone | `retention` | `5` | Number of snapshots to keep |
| `-t`, `--cmd-timeout` | managed, stand-alone | `cmd_timeout` | `300` | Timeout of each device command, in seconds |
| `-w`, `--workers` | all | `workers` | `10` | Devices collected in parallel (the scanner uses twice as many) |
| `-n`, `--network` | scanner | | | IPv4 network to scan, in CIDR notation; repeatable |
| `-i`, `--inventory` | scanner, stand-alone | `inventory` | `inventory.json` | Inventory file |
| `-s`, `--secrets` | scanner | | `secrets.yaml` | Credentials file |
| `-T`, `--timeout` | managed | `backend.timeout` | `300` | Timeout of backend requests, in seconds |
| `-u`, `--url` | managed | `backend.url` | `http://localhost:8000` | Backend URL |
| `--token` | managed | `backend.token` | | API token of a collector user |
| `--insecure` | managed | `backend.insecure` | off | Do not verify the backend TLS certificate |

Command-line options override `config.yaml`. The exception is the token: the `NETDOC_TOKEN`
environment variable takes precedence over both `--token` and `backend.token`.

## Scanner mode

```bash
netdoc-collector -s secrets.yaml -n 192.0.2.0/24 -n 198.51.100.0/24
```

The scanner checks TCP ports 22, 23, 80 and 443, and identifies hosts with SSH or Telnet open.
SSH is always preferred: each credential is tried in turn until one works, then Netmiko detects the
device type.

Telnet is used only when port 22 is closed, and only Cisco IOS and HP ProCurve are identified. Netmiko
cannot detect the device type over Telnet, so each credential is tried with both drivers and
`show version` confirms the platform. This means up to two login attempts per credential: mind the
lockout policy of your devices.

The devices found are merged into the inventory file. A file that is not valid JSON is renamed to
`<inventory>.invalid` and replaced.

## Stand-alone mode

```bash
netdoc-collector -i inventory.json -o ./output -w 10
```

To load the results into a backend later, for example from an isolated network, move the output
directory and run `netdoc import` (from netdoc-cli).

A device whose collection fails has `raw_payload: null` in its metadata file. The outputs collected
before the failure are still in its directory.

Devices that are not yet known to the backend (no `netdoc_id`) can be imported only if
`ansible_host` is an IP address.

## Managed mode

```bash
export NETDOC_TOKEN="<your-api-token>"
netdoc-collector --url https://netdoc.example.com
```

Each run claims at most one job and then exits. If the run crashes or is interrupted (Ctrl+C,
`SIGTERM`, or a closed terminal), the job is closed as failed, or as cancelled when the backend had asked to cancel it. After a cancellation, no
further command is sent to the devices.

A device whose collection stops early (for example a lost session) is reported as failed. Use
`nohup` to keep a run alive after the terminal is closed.

A device whose results cannot be pushed is reported as failed, and the run goes on with the others.
The run is aborted, and the job closed as failed, if a heartbeat fails or the token is refused.

Prefer `NETDOC_TOKEN` or `config.yaml` to `--token`,
because command-line arguments are visible to other local users. Use an `https://` URL: the token and
the job credentials are sent over this connection.

## Files

### config.yaml

```yaml
inventory: inventory.json
output: ./output
workers: 5
cmd_timeout: 240
retention: 5

backend:
  url: https://netdoc.example.com
  timeout: 120
  token: null
  insecure: false
```

### secrets.yaml

Used by the scanner. `username` and `password` are required, `secret` is the optional enable
password, `label` names the credential in the log, and `id` is stored in the inventory to record
which credential worked. To load the results into a backend later, `id` must be the ID of the same
credential in the backend.

```yaml
credentials:
  - id: 3f0c2a9e-5d6b-4a57-9a3e-2b1f6c8d4e10
    label: admin
    username: admin
    password: Passw0rd!
    secret: enable_secret
  - id: 8b4e1d72-0c3a-4f9b-a1d5-7e2c9b6f3a48
    label: readonly
    username: readonly
    password: read0nly
```

### inventory.json

An Ansible-style JSON inventory, the same format the backend returns. Each host requires
`ansible_host`, `ansible_user`, `ansible_password`, `netdoc_plugin` and `netmiko_device_type` in
`_meta.hostvars`: group variables are not read. A Telnet plugin needs a `_telnet` device type, and an
SSH plugin a device type without it. A host that breaks these rules is logged, skipped and counted as
failed, while the others are collected.

```json
{
  "_meta": {
    "hostvars": {
      "switch1.example.com": {
        "ansible_host": "192.0.2.10",
        "ansible_user": "admin",
        "ansible_password": "Passw0rd!",
        "ansible_become": "yes",
        "ansible_become_password": "enable_secret",
        "netdoc_plugin": "netmiko:cisco:ios:ssh",
        "netmiko_device_type": "cisco_ios"
      },
      "linux-host.example.com": {
        "ansible_host": "192.0.2.20",
        "ansible_user": "netdoc",
        "ansible_password": "secret",
        "netdoc_plugin": "netmiko:linux::ssh",
        "netmiko_device_type": "linux"
      }
    }
  },
  "all": {
    "hosts": ["switch1.example.com", "linux-host.example.com"]
  }
}
```

VRF-specific commands are run on Cisco IOS, NX-OS and XR, Huawei VRP and Linux. A VRF whose name
contains characters other than letters, digits and `_.:+@#=-` is skipped.

### Supported platforms

| `netdoc_plugin` | `netmiko_device_type` | Found by the scanner |
|---|---|---|
| `netmiko:allied_telesis:awplus:ssh` | `allied_telesis_awplus` | yes |
| `netmiko:aruba:aoscx:ssh` | `aruba_aoscx` | yes |
| `netmiko:cisco:ios:ssh` | `cisco_ios` | yes |
| `netmiko:cisco:ios:telnet` | `cisco_ios_telnet` | yes, if SSH is closed |
| `netmiko:cisco:nxos:ssh` | `cisco_nxos` | yes |
| `netmiko:cisco_xr:ssh` | `cisco_xr` | yes |
| `netmiko:hp:comware:ssh` | `hp_comware` | yes |
| `netmiko:hp:procurve:ssh` | `hp_procurve` | yes |
| `netmiko:hp:procurve:telnet` | `hp_procurve_telnet` | yes, if SSH is closed |
| `netmiko:huawei:vrp:ssh` | `huawei_vrp` | yes |
| `netmiko:linux::ssh` | `linux` | yes |

Cisco ACI switches are recognized by the scanner and skipped.

## Output

```text
output/
└── 20260101-120000/
    ├── switch1.example.com-meta.json   # metadata, raw and parsed outputs, logs
    └── switch1.example.com/
        ├── show-version.raw
        └── show-version.json
```

Only the latest `retention` snapshots are kept. The scanner in stand-alone mode writes the inventory
only. The log is written to `netdoc_collector.log` in the current directory.

## Security notes

- `inventory.json` holds passwords in clear text. The collector creates it, the log and the snapshots
  readable by their owner only. Protect `secrets.yaml`, `config.yaml` and an inventory written by
  hand the same way (`chmod 600`) and keep them out of version control.
- `config.yaml` is read from the current directory unless `-c` is given. It sets the backend URL,
  which receives the API token (also the one from `NETDOC_TOKEN`), and can disable TLS verification.
  Run the collector only from a directory you trust.
- Device configurations can contain secrets, so treat the snapshots as sensitive.
- SSH host keys are not verified, and Telnet sends credentials in clear text, also while scanning
  hosts whose port 23 is open and port 22 closed. Run the collector from a trusted management
  network.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success, or no job to claim |
| 1 | Interrupted by a signal, or unexpected error |
| 2 | Invalid command line, or at least one device (or the network scan) failed |
| 3 | The inventory file is not valid JSON |
| 4 | Neither an inventory nor a backend is configured |
| 5 | Invalid network |
| 6 | No credentials for the scanner |
| 7 | The job cannot be claimed |
| 9 | The run was aborted: a heartbeat failed or the token was refused |
| 10 | The job cannot be closed |
| 11 | The first heartbeat failed |
| 12 | Invalid inventory |
