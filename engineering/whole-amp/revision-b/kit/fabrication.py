"""Bind an RFQ checklist to reviewed schematics. No production or layout output."""
from hashlib import sha256
from inventory import ROOT, E, BOARDS, read

REQUIRED = {
    "identity": "Lock corresponding schematic and board revisions. Reconcile all pins, nets, footprints and exceptional connections.",
    "mechanical": "Check full-size fit, fasteners, insertion, tool access, cabinet clearance and wire routing.",
    "rules": "Set stack, copper weight, finished holes, creepage, clearance, insulation and actual plating minimum with the supplier.",
    "validation": "Run ERC, DRC, source-to-board, thermal and current checks on the final pair. Close every exception.",
    "bare_board": "Compare outline, layers, mask, markings, drills, slots, dimensions and test netlist with the released source.",
    "assembly": "Verify exact BOM, no-fit positions, socket and fastener instructions, placements, polarity, stencil and assembly-library eligibility.",
    "harness": "Issue keyed connector, wire, crimp and shield schedules. Check support work and independent earth hardware.",
    "price": "Request one usable set. Record minimum boards, setup, test, scrap, assembly, delivery, tax and corrections.",
    "release": "Check the final archive and its file hashes independently. Record approval before sending or ordering."
}


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def fabrication():
    records = []
    for k, board in BOARDS.items():
        source = E/(k+"-schematic.json")
        check, parts = read(k+"-schematic"), read(k+"-packages")
        assert not check["pcb_authorized"] and not check["hardware_verified"]
        assert not parts["hardware_verified"] and parts["issue_hash"] == sha(source)
        report = check["observed"]
        assert report["erc"]==0 and len(parts["parts"])==report["components"]
        assert report["pins"]==sum(len(row["pins"]) for row in parts["parts"])
        assert check["checks"]["after"]==check["checks"]["before"]
        for name, digest in check["files"].items():
            assert sha(ROOT/"cad"/k/name)==digest, name
        name = report["source"].rsplit("/",1)[-1]
        assert report["source"].endswith("/cad/"+k+"/"+name)
        records.append(dict(board=board, source=report["source"], sha256=check["files"][name],
                            schematic_receipt_sha256=sha(source), linked_files=len(check["files"]),
                            positions=report["components"], pins=report["pins"], desired_usable=1,
                            approved_boards=0, production_files=[], checks={k:"hold" for k in REQUIRED}))
    return dict(records=records, requirements=REQUIRED, layout="paused",
                purchase_approved=False, submission_approved=False, hardware_verified=False)
