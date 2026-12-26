# NetDoc Collector

NetDoc Collector is the discovery and data collection component of NetDoc. It connects to network
devices over SSH (Telnet for Cisco IOS and HP ProCurve), runs read-only commands and stores the
output for NetDoc to process.

## Installation

```bash
pip install netdoc-collector
netdoc-collector --help
```

Python 3.12 or 3.13 is required. To work on the code, see the contributing guide.

## Modes

| Mode | Selected when | What it does |
|---|---|---|
| Managed | a backend token is set | claims a job, collects its devices and networks, pushes the results |
| Scanner | no token and `-n` is given | scans the networks and writes the devices found to the inventory |
| Stand-alone | no token and no `-n` | collects the devices listed in the inventory |

A token in `NETDOC_TOKEN`, in `--token` or in `config.yaml` always selects managed mode.

## Quick start

Find the devices of a network, using the credentials in `secrets.yaml`:

```bash
netdoc-collector -s secrets.yaml -n 192.0.2.0/24
```

Collect them, storing the results in `./output`:

```bash
netdoc-collector -i inventory.json
```

Run a job of the NetDoc backend:

```bash
export NETDOC_TOKEN="<your-api-token>"
netdoc-collector --url https://netdoc.example.com
```

## Usage

The usage page (`docs/usage.md`) describes every option, the configuration files, the output and the
exit codes.

## Contributing

See `CONTRIBUTING.md`.
