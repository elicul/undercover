import argparse

from agent.main import cli

parser = argparse.ArgumentParser(description="Process waiting claims")
parser.add_argument("claim_id", nargs="?")
raise SystemExit(cli(parser.parse_args().claim_id))
