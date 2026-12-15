"""Run a private OpenSSH forward to PrePR for one phone on Wi-Fi or NetBird."""
import argparse
import hashlib
from ipaddress import IPv4Address, IPv4Network
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import subprocess


PRIVATE = tuple(map(IPv4Network, ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')))


def local_address(phone, wifi):
    if phone.is_loopback or phone.is_unspecified or phone.is_multicast:
        raise SystemExit('Expected phone IPv4 address')
    route = json.loads(subprocess.check_output(['ip', '-j', '-4', 'route', 'get', str(phone)]))[0]
    host = IPv4Address(route.get('prefsrc', '0.0.0.0'))
    if host.is_unspecified or host.is_loopback or host.is_multicast or host == phone:
        raise SystemExit('No usable local address for this phone')
    if wifi:
        device = route.get('dev', '')
        if not Path('/sys/class/net', device, 'wireless').is_dir():
            raise SystemExit('Phone route must use Wi-Fi')
        if 'gateway' in route or not any(phone in net and host in net for net in PRIVATE):
            raise SystemExit('Phone must be on the same private Wi-Fi network')
    elif route.get('dev') != 'wt0':
        raise SystemExit('Phone must be reachable through NetBird (wt0)')
    return host


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--wifi', action='store_true', help='Same private Wi-Fi instead of NetBird')
    parser.add_argument('phone', type=IPv4Address, help='Phone IPv4 address on the chosen network')
    parser.add_argument('public_key', type=Path, help='Android SSH public key (.pub)')
    args = parser.parse_args()
    if not os.geteuid():
        raise SystemExit('Run as the PrePR user, without sudo')
    host = local_address(args.phone, args.wifi)
    user = pwd.getpwuid(os.geteuid()).pw_name
    sshd = shutil.which('sshd') or '/usr/sbin/sshd'
    if not os.access(sshd, os.X_OK):
        raise SystemExit('OpenSSH server binary (sshd) required')
    key = args.public_key.read_text().strip()
    if not re.fullmatch(r'ssh-ed25519 [A-Za-z0-9+/=]+(?: [^\r\n]*)?', key):
        raise SystemExit('Expected one Ed25519 public key')
    os.umask(0o077)
    base = Path.home()/'.local/share/prepr/phone'
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    host_key = base/'host'
    if not host_key.exists():
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', host_key], check=True)
    # Separate key file per phone. Starting a second listener must not change the first.
    authorized = base / hashlib.sha256(key.encode()).hexdigest()
    authorized.write_text(key + '\n')
    options = [
        f'ListenAddress {host}', f'AllowUsers {user}@{args.phone}', f'AuthorizedKeysFile "{authorized}"',
        'AuthenticationMethods publickey', 'PasswordAuthentication no', 'KbdInteractiveAuthentication no',
        'MaxSessions 0', 'AllowStreamLocalForwarding no', 'AllowTcpForwarding local',
        'PermitOpen 127.0.0.1:18744', 'PidFile none', 'ClientAliveInterval 30', 'ClientAliveCountMax 3',
    ]
    print('Verify this host fingerprint on Android:', flush=True)
    subprocess.run(['ssh-keygen', '-lf', host_key], check=True)
    print(f'ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 '
          f'-L 127.0.0.1:18744:127.0.0.1:18744 -p 18745 {user}@{host}', flush=True)
    print('Chrome: http://127.0.0.1:18744/   Stop the tunnel on Android, then press Ctrl+C here.', flush=True)
    sshd = str(Path(sshd).resolve())
    os.execv(sshd, [sshd, '-D', '-e', '-f', '/dev/null', '-h', str(host_key), '-p', '18745',
                    *[arg for option in options for arg in ('-o', option)]])


if __name__ == '__main__':
    main()
