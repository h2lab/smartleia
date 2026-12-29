
[![GitHub license](https://img.shields.io/github/license/h2lab/smartleia)](https://github.com/h2lab/smartleia/blob/master/LICENSE.bsd3) [![Debian package](https://img.shields.io/debian/v/smartleia/unstable)](https://tracker.debian.org/pkg/smartleia) ![Build status](https://github.com/h2lab/smartleia/actions/workflows/main.yml/badge.svg)


# SmartLeia

This repository holds the source of the python package used to drive the LEIA
smartcard reader. With it, you will be able to:

    - Connect to the LEIA board
    - Choose parameters for the PSS/PTS negotiation
    - Send APDUs and receive the corresponding responses
    - Activate the DFU mode to download new firmware
    - Start a [Virtual SmartCard](https://frankmorgner.github.io/vsmartcard/) 
      client to use LEIA as a real smartcard reader (through pcscd)

The smartleia package should be compatible with **Python 3.6 and newer**.

### Check a connected reader

With discovery-capable firmware and other reader clients closed, run `smartleia doctor`. It lists LEIA USB interfaces, checks reader mode and detects card presence without sending a card command. Select one board with `--serial SERIAL`, or use `--port PATH` for a mapped command port. A container alias may hide the USB serial.

For a **known diagnostic or version-aware Funcard**, `smartleia doctor --funcard --json` also resets the card in T=0 and checks the application identifier and status. `--pcsc 'Virtual PCD 00 00'` additionally checks logical reader enumeration with pyscard; it does not prove a relay forwarded an APDU. Exit status is zero when the requested checks pass, one for a failed check, and two for invalid arguments. `python -m smartleia doctor` is equivalent.

### Record and compare two bench runs

```sh
smartleia doctor --funcard --record baseline.json
smartleia doctor --funcard --record current.json
smartleia compare baseline.json current.json
```

Use fresh filenames: recording never overwrites an existing report. Reports contain UTC time, installed SmartLEIA version and source fingerprint, transport, USB identity and individual check results. PC/SC enumeration is not a relayed application test. Compare exits 0 for a matching healthy bench, 1 for a difference or unverified identity, and 2 for invalid input. A port change alone is informational. Use `--redact` when recording a shareable report; removing the serial also removes the ability to confirm physical board identity.

## Installation

### From apt

If you use debian or ubuntu, smartleia should be packaged (in the
recent versions of the distros). Simply try:

```sh
apt install smartleia
```

### From git


You may need to use the last version of python builtin's setuptools to install
smartleia from git:

```sh
python -m pip install --upgrade pip setuptools wheel
```

```sh
git clone https://github.com/h2lab/smartleia
cd smartleia
pip install --user .;
```

## Using smartleia with PCSC

It is possible to use smartleia in a PCSC mode, where
it communicates with the PCSC daemon so that you can
use your existing tools (such as `opensc`) to communicate
with the smartcard transparently. Using this mode will require
the installation of `vsmartcard-vpcd` and `vsmartcard-vpicc`,
either from the sources in the [vsmartcard](https://github.com/frankmorgner/vsmartcard)
repository, or from your distro packages (this should be
packaged in recent debian and ubuntu distros):


```sh
apt install vsmartcard-vpcd vsmartcard-vpicc
```

Then, you can lauch PCSC daemon in a terminal:
```sh
pcscd -fad
```

And launch smartleia in PCSC relay mode:
```sh
python3 -m smartleia
```

Of course, you should have your LEIA (or equivalent) board
plugged in using USB as well as a smart card present in the
connector. PCSC should spot a new ATR if everything went fine.
