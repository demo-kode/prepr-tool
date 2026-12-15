# Android Chrome

Use a trusted phone. The tunnel gives apps on that phone access to the local PrePR
service, including all reviews and Ship it. Close the tunnel after reviewing.

## One-time setup

- Linux workstation with Python, iproute2, OpenSSH `sshd` and `ssh-keygen`.
  Only the binaries are needed. Leave the system SSH service off if unused.
- Android SSH client with local forwarding, such as OpenSSH in Termux.
  Create an Ed25519 key on the phone. Transfer only its public `.pub` file to the workstation.
- Use the same private Wi-Fi with client-to-client connections allowed, or connect
  both devices to NetBird. Allow only the phone to reach the workstation on TCP 18745.
  Use standard OpenSSH over the private network. [NetBird SSH](https://docs.netbird.io/manage/peers/ssh)
  has separate port forwarding requirements.

## Review

1. Start PrePR as usual. In the PrePR checkout run **one** command as your normal user.
   Replace the example address with the phone's current IPv4 address on that network.

   ```sh
   python3 tooling/phone.py --wifi 192.168.1.20 ~/phone.pub
   python3 tooling/phone.py 100.64.1.20 ~/phone.pub  # NetBird on wt0
   ```

2. Run the printed SSH command on Android. Verify the displayed host fingerprint matches
   the workstation. For a non-default phone key, add `-i path/to/key` after `ssh`.
   Keep the connection active. The listener accepts the specified key and source address,
   allows only forwarding to PrePR, and denies shell sessions. It keeps its own host key
   in `~/.local/share/prepr/phone`.
3. Bookmark [PrePR](http://127.0.0.1:18744/) in Chrome. Open a review, post comments
   or tap **Ship it**. The host runner handles submission. Check the status before
   resubmitting after connection loss.
4. Disconnect the Android tunnel when done or stop the launcher with Ctrl+C.
   The launcher waits two minutes for one connection and closes the listening port
   on acceptance. The tunnel ends on disconnect or after 15 minutes. Closing a Chrome
   tab alone leaves the SSH client connected. Restart both ends for a fresh session.

`review.py phone-off` revokes the separate Codex preview. It does not stop SSH.

Keep the Docker port bound to loopback. Never expose the unauthenticated web service
on Wi-Fi or the VPN.
