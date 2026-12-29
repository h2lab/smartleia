import code
import sys

import smartleia as sl

leia = None


def t0():
    leia.configure_smartcard(protocol_to_use=0)


def t1():
    leia.configure_smartcard(protocol_to_use=1)


def configure(*args, **kwargs):
    leia.configure_smartcard(*args, **kwargs)


def dfu():
    leia.dfu()


def main():
    global leia
    if sys.argv[1:]:
        import argparse
        from .doctor import add_doctor, run
        from .bench import compare_files

        parser = argparse.ArgumentParser(prog="smartleia", description="Without arguments, start the PC/SC relay.")
        commands = parser.add_subparsers(dest="command")
        add_doctor(commands)
        compare = commands.add_parser("compare", help="compare two saved bench reports offline")
        compare.add_argument("baseline")
        compare.add_argument("current")
        compare.add_argument("--json", action="store_true")
        args = parser.parse_args()
        return compare_files(args) if args.command == "compare" else run(args)

    try:
        leia = sl.LEIA()
    except:
        print("Error: are you sure that your LEIA board is connected?")
        sys.exit(42)

    try:
        leia.configure_smartcard()
    except:
        try:
            leia.configure_smartcard(negotiate_pts=False)
        except:
            print("Error: are you sure that a smartcard is inserted in the LEIA board?")
            sys.exit(42)

    try:
        leia.pcsc_relay()
    except:
        print(
            "Error: error in pcsc_relay, is PCSCD running? Launch in a terminal with 'pcscd -fad'"
        )
        sys.exit(42)

    code.interact(
        local=locals(),
        banner="""

        The connection with LEIA is opened and is connected to pcscd through virtualsmartcard.

        You can change the link with the smartcard with the following commands :

            configure( protocol_to_use=0,
                       ETU_to_use=...,
                       freq_to_use=...,
                       negotiate_pts=True,
                       negotiate_baudrate=True)

            t0()    Equivalent to configure(protocol_to_use=0)
            t1()    Equivalent to configure(protocol_to_use=1)
            dfu()

        You have access to leia through the `leia` variable.

        Type exit() or CTRL-D to exit.

        """,
    )

    leia.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
