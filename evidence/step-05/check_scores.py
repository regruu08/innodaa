from pathlib import Path
import json, runpy, shutil, sys, tempfile
project=Path.cwd()
logs=project.parent/"logs"
batch=project/"runs/judge-final/packages"
pkg=batch/"click-prompt-retry-limit/tests"
score=runpy.run_path(str(pkg/"score_results.py"))["score_directory"]
with tempfile.TemporaryDirectory() as work:
    dest=Path(work)
    shutil.copyfile(logs/"mutation.xml",dest/"step3-combined.xml")
    actual=score(pkg,dest)
    print("Actual deliberately weakened implementation",json.dumps(actual.to_dict(),indent=2))
    assert actual.valid and actual.reward==0.8 and actual.feature_passed==4 and actual.regression_passed==5
    tests=dest/"tests"
    tests.mkdir()
    (tests/"fail_to_pass.json").write_text(json.dumps(["tests/test_f.py::test_a","tests/test_f.py::test_b"]))
    (tests/"pass_to_pass.json").write_text(json.dumps(["tests/test_r.py::test_r"]))
    def case(file,name,outcome):
        return '<testcase classname="tests.'+file+'" name="'+name+'">'+outcome+'</testcase>'
    xml=dest/"step3-combined.xml"
    for states,valid,reward in [(("fail","fail","pass"),True,0),(("pass","fail","pass"),True,.5),(("pass","pass","pass"),True,1),(("pass","pass","fail"),True,0),(("pass","skip","pass"),False,0),(("pass","missing","pass"),False,0),(("pass","duplicate","pass"),False,0)]:
        tags={"fail":"<failure/>","pass":"","skip":"<skipped/>","duplicate":""}
        cases=[]
        for name,file,st in zip(("test_a","test_b","test_r"),("test_f","test_f","test_r"),states,strict=True):
            if st!="missing":
                cases.extend([case(file,name,tags[st])]*(2 if st=="duplicate" else 1))
        xml.write_text("<testsuite>"+"".join(cases)+"</testsuite>")
        result=score(tests,dest)
        print(states,result.valid,result.reward)
        assert (result.valid,result.reward)==(valid,reward)
    xml.unlink()
    result=score(tests,dest)
    assert not result.valid and result.reward==0
    print("No XML",result.valid,result.reward)
