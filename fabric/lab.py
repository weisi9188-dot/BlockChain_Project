"""Isolated two-organization Fabric 2.5 trial. Linux / WSL, loopback only."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time
import yaml
from check import check

HOST = "127.0.0.1"
ORDERER = f"{HOST}:19050"
CHANNEL = "sampling"
HERE = Path(__file__).resolve().parent


def write_config(home, work):
    def spec(name):
        return dict(Name=name, Domain=f"{name.lower()}.lab", EnableNodeOUs=True,
                    Specs=[dict(Hostname="node", SANS=[HOST])])
    conf = {"OrdererOrgs": [spec("Ordering")], "PeerOrgs": [spec("Org1"), spec("Org2")]}
    Path("ids.yaml").write_text(yaml.safe_dump(conf))
    call("cryptogen", "generate", "--config=ids.yaml", "--output=ids")

    def org(name):
        ordering = name == "Ordering"
        domain = name.lower() + ".lab"
        folder = "ordererOrganizations" if ordering else "peerOrganizations"
        msp = name + "MSP"
        props = dict(Name=msp, ID=msp, MSPDir=str(work / "ids" / folder / domain / "msp"))
        roles = dict(Readers="member", Writers="member", Admins="admin")
        if ordering:
            props["OrdererEndpoints"] = [ORDERER]
        else:
            roles["Endorsement"] = "peer"
        props["Policies"] = {k: {"Type": "Signature", "Rule": f"OR('{msp}.{role}')"}
                             for k, role in roles.items()}
        return props

    def load(name):
        return yaml.safe_load((home / "config" / name).read_text())
    base = load("configtx.yaml")
    profile = base["Channel"].copy()
    app = base["Application"].copy()
    app["Organizations"] = [org("Org1"), org("Org2")]
    app["Capabilities"] = base["Capabilities"]["Application"]
    ordering = base["Orderer"].copy()
    ordering.pop("Addresses", None)
    ordering.pop("Kafka", None)
    tls = work / "ids/ordererOrganizations/ordering.lab/orderers/node.ordering.lab/tls"
    cert = str(tls / "server.crt")
    ordering.update(Organizations=[org("Ordering")], OrdererType="etcdraft", BatchTimeout="250ms",
                    Capabilities=base["Capabilities"]["Orderer"],
                    EtcdRaft={"Consenters": [dict(Host=HOST, Port=19050,
                                                   ClientTLSCert=cert, ServerTLSCert=cert)]})
    profile.update(Application=app, Orderer=ordering, Capabilities=base["Capabilities"]["Channel"])
    Path("configtx.yaml").write_text(yaml.safe_dump({"Profiles": {"Lab": profile}}))
    core = load("core.yaml")
    core["chaincode"]["externalBuilders"] = [
        dict(name="ccaas_builder", path=str(home / "builders/ccaas"))]
    Path("core.yaml").write_text(yaml.safe_dump(core))
    order = load("orderer.yaml")
    general = order["General"]
    general.update(ListenAddress=HOST, ListenPort=19050, BootstrapMethod="none",
                   LocalMSPID="OrderingMSP", LocalMSPDir=str(tls.parent / "msp"))
    ca, key = str(tls / "ca.crt"), str(tls / "server.key")
    general["TLS"].update(Enabled=True, Certificate=cert, PrivateKey=key, RootCAs=[ca])
    general["Cluster"].update(ClientCertificate=cert, ClientPrivateKey=key, RootCAs=[ca])
    order["ChannelParticipation"]["Enabled"] = True
    order["FileLedger"]["Location"] = str(work / "ledger")
    order["Consensus"] = {"WALDir": str(work / "wal"), "SnapDir": str(work / "snap")}
    order["Operations"]["ListenAddress"] = HOST + ":19043"
    order["Admin"]["ListenAddress"] = HOST + ":19053"
    order["Admin"]["TLS"].update(Enabled=True, Certificate=cert, PrivateKey=key,
                                  ClientAuthRequired=True, ClientRootCAs=[ca], RootCAs=[ca])
    Path("orderer.yaml").write_text(yaml.safe_dump(order))
    call("configtxgen", "-profile", "Lab", "-channelID", CHANNEL, "-outputBlock", "genesis.block")
    return ca, cert, key


def peer_env(i, admin=True):
    domain = f"org{i}.lab"
    root = Path.cwd() / "ids/peerOrganizations" / domain
    node = root / "peers" / f"node.{domain}"
    identity = root / "users" / f"Admin@{domain}" if admin else node
    addr = f"{HOST}:{19050+i*10+1}"
    return dict(CORE_PEER_ID=f"node.{domain}", CORE_PEER_ADDRESS=addr,
                CORE_PEER_LISTENADDRESS=addr, CORE_PEER_GOSSIP_BOOTSTRAP=addr,
                CORE_PEER_CHAINCODELISTENADDRESS=f"{HOST}:{19050+i*10+2}",
                CORE_OPERATIONS_LISTENADDRESS=f"{HOST}:{19050+i*10+3}",
                CORE_PEER_LOCALMSPID=f"Org{i}MSP", CORE_PEER_MSPCONFIGPATH=str(identity/"msp"),
                CORE_PEER_FILESYSTEMPATH=str(Path.cwd()/f"data{i}"),
                CORE_LEDGER_SNAPSHOTS_ROOTDIR=str(Path.cwd()/f"snapshots{i}"),
                CORE_PEER_TLS_ENABLED="true", CORE_PEER_TLS_ROOTCERT_FILE=str(node/"tls/ca.crt"),
                CORE_PEER_TLS_CERT_FILE=str(node/"tls/server.crt"),
                CORE_PEER_TLS_KEY_FILE=str(node/"tls/server.key"))


def call(*cmd, env=None):
    result = subprocess.run(cmd, env={**os.environ, **(env or {})}, capture_output=True,
                            text=True, timeout=50)
    if result.returncode:
        raise RuntimeError(f"{cmd[:3]}: {result.stderr[-1500:]} {result.stdout[-200:]}")
    return result.stdout.strip()


def start(stack, name, args, port, env=None):
    log = Path(name + ".log")
    stream = stack.enter_context(log.open("w"))
    proc = subprocess.Popen(args, stdout=stream, stderr=stream, env={**os.environ, **(env or {})})

    def stop():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=4)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
    stack.callback(stop)
    for _ in range(100):
        time.sleep(.15)
        if proc.poll() is not None:
            break
        try:
            with socket.create_connection((HOST, port), timeout=.2):
                return
        except OSError:
            pass
    raise RuntimeError(f"{name} failed: {log.read_text()[:1600]}")


def retry(*args, **kwargs):
    for attempt in range(20):
        try:
            return call(*args, **kwargs)
        except RuntimeError:
            if attempt == 19:
                raise
            time.sleep(.6)


def experiment(stack, home, block_id, digest, extension=None):
    ca, cert, key = write_config(home, Path.cwd())
    start(stack, "ordering", ["orderer"], 19050)
    joined = call("osnadmin", "channel", "join", "--channelID", CHANNEL,
                  "--config-block", "genesis.block", "-o", HOST + ":19053",
                  "--ca-file", ca, "--client-cert", cert, "--client-key", key)
    if "201" not in joined:
        raise RuntimeError(joined + Path("ordering.log").read_text()[-800:])
    connection = dict(address=HOST + ":19099", dial_timeout="5s", tls_required=False)
    Path("connection.json").write_text(json.dumps(connection))
    Path("metadata.json").write_text(json.dumps(dict(path="", type="ccaas", label="audit")))
    call("tar", "czf", "code.tar.gz", "connection.json")
    call("tar", "czf", "audit.tgz", "metadata.json", "code.tar.gz")
    package = "audit:" + sha256(Path("audit.tgz").read_bytes()).hexdigest()
    start(stack, "contract", [str(home / "audit")], 19099, dict(CCID=package))
    ordering = ["-o", ORDERER, "--tls", "--cafile", ca]
    lifecycle = ["peer", "lifecycle", "chaincode"]
    params = ["--channelID", CHANNEL, "--name", "audit", "--version", "1", "--sequence", "1",
              "--signature-policy", "AND('Org1MSP.peer','Org2MSP.peer')", *ordering]
    endpoints = []
    for i in (1, 2):
        start(stack, f"org{i}", ["peer", "node", "start"], 19050+i*10+1, peer_env(i, False))
        env = peer_env(i)
        retry("peer", "channel", "join", "-b", "genesis.block", env=env)
        call(*lifecycle, "install", "audit.tgz", env=env)
        retry(*lifecycle, "approveformyorg", "--package-id", package, *params, env=env)
        endpoints += ["--peerAddresses", env["CORE_PEER_ADDRESS"],
                      "--tlsRootCertFiles", env["CORE_PEER_TLS_ROOTCERT_FILE"]]
    retry(*lifecycle, "commit", *params, *endpoints, env=peer_env(1))

    def invoke(i, method, *args, denied=None):
        data = json.dumps({"Args": [method, block_id, *args]})
        try:
            call("peer", "chaincode", "invoke", "-C", CHANNEL, "-n", "audit", "-c", data,
                 "--waitForEvent", *ordering, *endpoints, env=peer_env(i))
        except RuntimeError as exc:
            if denied and denied in str(exc):
                return
            raise
        if denied:
            raise RuntimeError(f"unexpectedly allowed {method}")

    def query(i, method, *args):
        return retry("peer", "chaincode", "query", "-C", CHANNEL, "-n", "audit", "-c",
                     json.dumps({"Args": [method, block_id, *args]}), env=peer_env(i))

    invoke(1, "Register")
    if extension:
        return extension(invoke, query)
    invoke(2, "Grant", denied="owner only")
    invoke(2, "Audit", digest, denied="audit denied")
    invoke(1, "Grant")
    invoke(2, "Audit", digest)
    receipt = query(1, "Receipt", digest)
    if not receipt or query(2, "Receipt", digest) != receipt:
        raise RuntimeError("receipts disagree")
    invoke(1, "Revoke")
    invoke(2, "Audit", digest, denied="audit denied")
    if query(2, "Status") != "private":
        raise RuntimeError("revocation not visible")
    return dict(channel=CHANNEL, dataset=block_id, evidence_sha256=digest, audit_tx=receipt,
                organizations=["Org1MSP", "Org2MSP"], unauthorized_grant="denied",
                before_grant="denied", after_grant="recorded", after_revoke="denied",
                same_receipt=True, environment="single-host ephemeral Fabric only")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("home", type=Path, help="Linux directory containing bin, builders, config and audit")
    p.add_argument("evidence", type=Path, help="exported batch attestation")
    p.add_argument("receipt", type=Path)
    args = p.parse_args()
    home, receipt = args.home.resolve(), args.receipt.resolve()
    dataset, digest = check(args.evidence)
    if receipt.exists():
        p.error("use a fresh receipt path")
    os.environ["PATH"] = str(home / "bin") + ":" + os.environ["PATH"]
    with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
        original = Path.cwd()
        os.chdir(tmp)
        stack.callback(os.chdir, original)
        os.environ.update(FABRIC_CFG_PATH=tmp, FABRIC_LOGGING_SPEC="warning")
        result = experiment(stack, home, dataset, digest)
        with receipt.open("x") as output:
            json.dump(result, output, indent=2)
        print(json.dumps(result))
