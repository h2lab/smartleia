"""Read-only bench diagnostics for discovery-capable LEIA firmware."""
import json
import os

from serial.tools.list_ports import comports

from . import LEIA, LEIAException, ReaderModeError, T, __version__, create_APDU_from_bytes


def add_doctor(commands):
    p = commands.add_parser('doctor', description='Inspect an idle discovery-capable LEIA. Stop other reader clients first.')
    select = p.add_mutually_exclusive_group()
    select.add_argument('--port', help='LEIA command port or container alias')
    select.add_argument('--serial', help='LEIA USB serial number')
    p.add_argument('--funcard', action='store_true', help='reset a known Funcard in T=0 and check GET VERSION')
    p.add_argument('--pcsc', metavar='SLOT', help='also require this exact PC/SC logical reader to be listed; does not start a relay')
    p.add_argument('--json', action='store_true', help='emit a machine-readable report')
    p.add_argument('--record', metavar='FILE', help='save a new bench report (never overwrite)')
    p.add_argument('--redact', action='store_true', help='omit board serials, paths and free-form errors from output')


def diagnose(args):
    rows = []

    def record(layer, state, detail, action=None):
        row = dict(layer=layer, state=state, detail=detail)
        if action:
            row['next'] = action
        rows.append(row)

    ports = [p for p in comports() if (p.vid, p.pid) == (LEIA.USB_VID, LEIA.USB_PID)]
    record('usb', 'info', [dict(port=p.device, serial=p.serial_number) for p in ports])
    if args.pcsc:
        try:
            from smartcard.System import readers
            from smartcard.Exceptions import SmartcardException
            from smartcard.pcsc.PCSCExceptions import EstablishContextException
        except ImportError as exc:
            record('pcsc', 'fail', str(exc), 'Install pyscard in this Python environment.')
        else:
            try:
                slots = [str(r) for r in readers()]
            except (SmartcardException, EstablishContextException) as exc:
                record('pcsc', 'fail', str(exc), 'Check pcscd and access to its socket.')
            else:
                if args.pcsc in slots:
                    record('pcsc', 'ok', args.pcsc)
                else:
                    record('pcsc', 'fail', slots, 'Select an existing logical reader or check the virtual reader driver.')
    else:
        record('pcsc', 'skipped', 'Use --pcsc SLOT to check enumeration.')

    try:
        board = LEIA.open_discovered(device=args.port, serial_number=args.serial)
    except ReaderModeError as exc:
        record('mode', 'fail', exc.mode, 'Return LEIA to reader mode before retrying.')
        return rows
    except (OSError, RuntimeError) as exc:
        record('discovery', 'fail', str(exc), 'Check USB mapping and permissions, close other clients, and select one command port or serial.')
        return rows

    try:
        port = next((p for p in ports if os.path.realpath(p.device) == os.path.realpath(board.device)), None)
        record('mode', 'ok', dict(mode='reader', port=board.device, serial=port.serial_number if port else None))
        layer = 'card'
        if not board.is_card_inserted():
            record(layer, 'fail', 'absent', 'Insert the card in the LEIA slot.')
        else:
            record(layer, 'ok', 'present')
            if args.funcard:
                layer = 'atr'
                board.configure_smartcard(protocol_to_use=T.T0, negotiate_pts=False, negotiate_baudrate=False)
                record(layer, 'ok', bytes(board.get_ATR().normalized()).hex())
                layer = 'application'
                response = board.send_APDU(create_APDU_from_bytes([0x80, 0xca, 0, 0, 12]))
                data = bytes(response.data)
                sw = '{:02X}{:02X}'.format(response.sw1, response.sw2)
                if sw == '9000' and data in (b'LEIA-DIAG-01', b'LEIA-FUNC-01'):
                    record(layer, 'ok', dict(version=data.decode('ascii'), sw=sw))
                else:
                    record(layer, 'fail', dict(data_hex=data.hex(), sw=sw), 'Verify the card application; an ATR is not a version check.')
            else:
                record('atr', 'skipped', 'No card reset requested.')
                record('application', 'skipped', 'Use --funcard only with a known Funcard.')
    except (OSError, LEIAException) as exc:
        record(layer, 'fail', str(exc), 'Check card seating and confirm the card supports the requested operation.')
    finally:
        board.ser.close()
    return rows


def run(args):
    checks = diagnose(args)
    ok = not any(c['state'] == 'fail' for c in checks)
    from .bench import report, save
    result = report(checks, args.redact)
    if args.record:
        try:
            save(args.record, result)
        except OSError as exc:
            import sys
            print('Cannot save bench report: {}'.format(exc), file=sys.stderr)
            return 2
    checks = result['checks']
    if args.json:
        print(json.dumps(result))
    else:
        print('SmartLEIA {}'.format(__version__))
        for c in checks:
            print('{layer}: {state} — {detail}'.format(**c))
            if 'next' in c:
                print('  Next: {}'.format(c['next']))
    return 0 if ok else 1
