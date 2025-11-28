# backend/netlist_parser.py
import json
from typing import Dict

def parse_yosys_json_to_graph(netlist_json_text: str, top_module_name: str = None) -> Dict:
    """
    Parse Yosys write_json output into {nodes: [...], edges: [...]}
    Nodes: cells and nets (prefix nets with 'net::')
    Edges: connect cell -> net
    """
    data = json.loads(netlist_json_text)
    modules = data.get("modules", {})
    if not modules:
        return {"nodes": [], "edges": [], "error": "no modules"}
    if not top_module_name:
        top_module_name = next(iter(modules.keys()))
    if top_module_name not in modules:
        top_module_name = next(iter(modules.keys()))
    mod = modules[top_module_name]
    cells = mod.get("cells", {}) or {}
    nets = mod.get("nets", {}) or {}

    nodes = []
    edges = []

    # add cell nodes
    for cname, info in cells.items():
        ctype = info.get("type", "cell")
        nodes.append({"id": cname, "type": "cell", "label": f"{cname}\\n{ctype}"})

    # add nets as nodes
    for netname, _ in nets.items():
        nid = f"net::{netname}"
        nodes.append({"id": nid, "type": "net", "label": netname})

    # connect cell -> nets (connections may list bit names)
    for cname, info in cells.items():
        conns = info.get("connections", {}) or {}
        for port, netbits in conns.items():
            for nb in netbits:
                nb_str = nb.split(":")[0] if isinstance(nb, str) and ":" in nb else str(nb)
                net_id = f"net::{nb_str}"
                # if missing net node, create it
                if not any(n["id"] == net_id for n in nodes):
                    nodes.append({"id": net_id, "type": "net", "label": nb_str})
                edges.append({"id": f"e::{cname}::{net_id}::{port}", "source": cname, "target": net_id, "label": port})
    return {"top_module": top_module_name, "nodes": nodes, "edges": edges}
