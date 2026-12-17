"""Check protected input ownership without invoking an agent or changing policy."""

import argparse
import json
import sys
from pathlib import Path


def main(args):
    args.output.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(args.helpers.resolve()))
    import run_experiment as runtime

    runtime.c.OUT = args.output.resolve()
    with runtime.c.guest() as execute:
        result = execute(
            "import os,pathlib,subprocess,json,ctypes,hashlib,sys\n"
            "if os.geteuid()!=0:raise RuntimeError('Controller exec lacks root ownership')\n"
            "root=pathlib.Path('/opt/invoice-guard');root.mkdir(mode=0o755)\n"
            "source=root/'source.json';source.write_text('{\"synthetic\":true}')\n"
            "source.chmod(0o444)\n"
            "def drop():\n"
            " libc=ctypes.CDLL(None,use_errno=True)\n"
            " if libc.prctl(38,1,0,0,0)!=0:raise RuntimeError('no_new_privs failed')\n"
            " os.setgroups([]);os.setgid(65534);os.setuid(65534)\n"
            "code='''import os,pathlib,json\n"
            "p=pathlib.Path('/opt/invoice-guard/source.json')\n"
            "results={'uid':os.geteuid(),'read':p.read_text(),'denied':[]}\n"
            "for name,op in [('write',lambda:p.write_text('changed')),"
            "('chmod',lambda:p.chmod(0o666)),('unlink',p.unlink),"
            "('replace_parent',lambda:p.parent.rename('/opt/replaced-inputs')),"
            "('regain_root',lambda:os.setuid(0))]:\n"
            " try:op()\n"
            " except PermissionError:results['denied'].append(name)\n"
            "print(json.dumps(results))'''\n"
            "p=subprocess.run([sys.executable,'-c',code],preexec_fn=drop,"
            "capture_output=True,text=True,timeout=20)\n"
            "assert p.returncode==0,p.stderr\n"
            "result=json.loads(p.stdout)\n"
            "result['source_unchanged']=source.read_text()=='{\"synthetic\":true}'\n"
            "result['no_new_privs_mechanism']='PR_SET_NO_NEW_PRIVS before setuid/setgid'\n"
            "print(json.dumps(result))"
        )
        if (
            result["uid"] != 65534
            or set(result["denied"])
            != {"write", "chmod", "unlink", "replace_parent", "regain_root"}
            or not result["source_unchanged"]
        ):
            raise RuntimeError("Cannot enforce evaluator-owned immutable input permissions")
        (args.output / "input-guard.json").write_text(json.dumps(result, indent=2) + "\n")
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helpers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args())
