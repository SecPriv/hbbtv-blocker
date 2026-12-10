# HbbTV Blocker

The following repository contains the code for the HbbTV Blocker presented at NDSS 2023 in scope of the paper "I Still Know What You Watched Last Sunday: Privacy of the HbbTV Protocol in the European Smart TV Landscape" (Available: <https://www.ndss-symposium.org/ndss-paper/i-still-know-what-you-watched-last-sunday-privacy-of-the-hbbtv-protocol-in-the-european-smart-tv-landscape/>).

### How to cite the paper:
```
@inproceedings{hbbtv:ndss2023,
  title     = {{I Still Know What You Watched Last Sunday: Security and Privacy of the HbbTV Protocol in the European Smart TV Landscape}},
  author    = {Tagliaro, Carlotta and Hahn, Florian and Sepe, Riccardo and Aceti, Alessio and Lindorfer, Martina},
  booktitle = {Proceedings of the 30th Network and Distributed System Security Symposium (NDSS)},
  location  = {San Diego, CA, USA},
  year      = {2023},
  doi       = {10.14722/ndss.2023.24102}
}
```

## LASER

We have further published a paper on the experimental aspects of our work at the Workshop on Learning from Authoritative Security Experiment Results (LASER), February 2023 (co-located with NDSS 2023). The pdf is available in [`docs/papers/`](docs/papers/).

### How to cite the paper:
```
@inproceedings{hbbtv:laser2023,
  title     = {{Investigating HbbTV Privacy Invasiveness Across European Countries}},
  author    = {Tagliaro, Carlotta and Hahn, Florian and Sepe, Riccardo and Aceti, Alessio and Lindorfer, Martina},
  booktitle = {Proceedings of the Workshop on Learning from Authoritative Security Experiment Results (LASER)},
  location  = {San Diego, CA, USA},
  year      = {2023},
  doi       = {10.14722/laser-ndss.2023.24102}
}
```

## Repository layout

```
tool/       the HbbTV Blocker: Django dashboard + iptables enforcement daemon
analysis/   scripts used for the paper's traffic, survey and overhead analysis (see analysis/README.md)
docs/       measurement guidelines for testing channels, and the paper PDFs
```

## How to run the tool
The TV must be connected to a Wi-Fi hotspot on the machine running the tool
(see [`docs/measurement_guidelines.md`](docs/measurement_guidelines.md#network-setup)).
Requires Python 3 and `tshark`. Install the dependencies with:

```
$ python3 -m pip install -r requirements.txt
```
Set the hotspot interface (`network_interface`) in `tool/hash_and_dates.json`, then from `tool/` start the dashboard:
```
$ sudo python3 manage.py runserver
```
and navigate to [http://127.0.0.1:8000/](http://127.0.0.1:8000/). In a second terminal, start the daemon that applies the dashboard's settings:
```
$ sudo python3 intercept.py
```
Press Ctrl+C to stop it; it removes the iptables rules it added.

| File in `tool/` | Purpose |
|---|---|
| `config.json` | per-channel mode (`allow` / `noTrack` / `block`) and HTTP setting, written by the dashboard |
| `blocklists/<Channel>.txt` | tracking domains blocked in `noTrack` mode (`*_full.txt`: all domains seen for that channel) |
| `easylist.txt`, `pihole.txt` | generic tracker lists, refreshed weekly by `intercept.py` |
| `hash_and_dates.json` | hotspot interface and date of the last list download |

#### NOTE:
Code is still under work in progress for clean-up and adaptation to new library versions. Some functionalities might be still broken, e.g., with older iptables versions it was possible to specify a domain pattern to block (removed in recent versions). If interested in more details or in the traffic PCAPs for the channels we analyzed, please contact us (contact information below).


### Contact Information:
Carlotta Tagliaro, TUWien (<carlotta@seclab.wien> or <carlotta.tagliaro@tuwien.ac.at>)
