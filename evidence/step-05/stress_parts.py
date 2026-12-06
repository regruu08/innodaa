"""Run native pytest selectors in independent processes and prove exact JUnit coverage."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
root=Path.cwd()
logs=Path(__file__).resolve().parent/"stress-parts"
logs.mkdir(exist_ok=False)
env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1"}
prefix=[sys.executable,"-m","pytest","-o","addopts=","-m","stress","-q","-p","no:cacheprovider"]
collect=subprocess.run([*prefix,"--collect-only"],cwd=root,env=env,capture_output=True,text=True,check=True)
selectors=[line.strip() for line in collect.stdout.splitlines() if line.startswith("tests/") and "::" in line]
assert len(set(selectors))==len(selectors)==31000
groups={}
for selector in selectors:
    groups.setdefault(selector.split("[",1)[0],[]).append(selector)
jobs=[]
for node,members in groups.items():
    if node.endswith("test_stress_gc_between_invocations"):
        for i in range(0,len(members),250):
            jobs.append((f"gc-{i:05d}",members[i:i+250],False))
    else:
        jobs.append((f"group-{len(jobs):02d}",members,True))
def work(job):
    label,expected,whole=job
    args=[expected[0].split("[",1)[0]] if whole else ["@"+str(logs/(label+".args"))]
    if not whole: (logs/(label+".args")).write_text("\n".join(expected)+"\n",encoding="utf-8")
    xml=logs/(label+".xml")
    command=[*prefix,"--junitxml="+str(xml),*args]
    start=time.monotonic()
    with (logs/(label+".log")).open("wb") as stream:
        rc=subprocess.run(command,cwd=root,env=env,stdout=stream,stderr=subprocess.STDOUT).returncode
    assert rc==0,(label,rc)
    expected_keys={}
    for node in expected:
        name,param_sep,params=node.partition("[")
        file,*parts=name.split("::")
        expected_keys[(".".join([file[:-3].replace("/","."),*parts[:-1]]),parts[-1]+param_sep+params)]=node
    seen=set(); skipped=0
    for case in ET.parse(xml).iter("testcase"):
        key=(case.attrib["classname"],case.attrib["name"])
        node=expected_keys[key]
        assert node not in seen and case.find("error") is None and case.find("failure") is None
        seen.add(node)
        skipped+=case.find("skipped") is not None
    assert seen==set(expected)
    result={"command":command,"cwd":str(root),"exit":rc,"seconds":round(time.monotonic()-start,2),"selected":len(seen),"passed":len(seen)-skipped,"skipped":skipped}
    (logs/(label+".json")).write_text(json.dumps(result,indent=2))
    print(label,len(seen),skipped,result["seconds"],flush=True)
    return result
with ThreadPoolExecutor(4) as pool:
    results=list(pool.map(work,jobs))
totals={k:sum(row[k] for row in results) for k in ("selected","passed","skipped")}
assert totals=={"selected":31000,"passed":30000,"skipped":1000},totals
print(totals,flush=True)
(logs/"summary.json").write_text(json.dumps(totals,indent=2))
