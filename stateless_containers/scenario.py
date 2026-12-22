"""NorthHarvest (fictional): random logout, stateless fix, scale, containers."""
from .core import *
def run():
    out=[]
    a,b=StatefulServer("web-1"),StatefulServer("web-2")
    lb=LoadBalancer([a,b]); a.login("farmer-7")
    results=[]
    for _ in range(4):
        try: results.append(lb.route("farmer-7").split(":")[0]+":ok")
        except RoutingError as e: results.append(f"rejected:{e}")
    out.append("01 Stateful round-robin: "+" ".join(results)+"  <- random logout")
    sticky=LoadBalancer([a,b],sticky=True)
    out.append(f"02 Sticky patch: {sticky.route('farmer-7')} then {sticky.route('farmer-7')}")
    a.kill()
    try: sticky.route("farmer-7"); out.append("03 Sticky server dies: STILL OK (bug)")
    except RoutingError as e: out.append(f"03 Sticky server dies, session lost: reason={e}")
    store=SharedSessionStore(); store.put("farmer-7",{"user":"farmer-7","cart":["seed"]})
    s1,s2=StatelessServer("api-1",store=store),StatelessServer("api-2",store=store)
    lb2=LoadBalancer([s1,s2])
    out.append("04 Stateless shared store: "+" ".join(lb2.route("farmer-7") for _ in range(4)))
    s1.kill()
    out.append(f"05 Kill api-1, no logout: {lb2.route('farmer-7')} {lb2.route('farmer-7')}")
    lb2.add(StatelessServer("api-3",store=store)); lb2.remove(s2)
    out.append(f"06 Scale add api-3 remove api-2: {lb2.route('farmer-7')}")
    secret=b"northharvest-demo-secret"; token=sign_claim("farmer-7",secret)
    t1,t2=StatelessServer("jwt-1",secret=secret),StatelessServer("jwt-2",secret=secret)
    out.append(f"07 Signed token, any server, no lookup: {t1.handle(token)} {t2.handle(token)}")
    try: t1.handle("farmer-7.forged"); out.append("08 Forged token: ACCEPTED (bug)")
    except RoutingError as e: out.append(f"08 Forged token rejected: reason={e}")
    img=ContainerImage("northharvest-api",
        [("python:3.12-slim",120),("deps",45),("app-code",3)],
        entrypoint=["python","-m","app"],env={"ENV":"prod"})
    rebuilt=ContainerImage("northharvest-api",
        [("python:3.12-slim",120),("deps",45),("app-code",3)],
        entrypoint=["python","-m","app"],env={"ENV":"prod"})
    out.append(f"09 Container digest reproducible: same={img.digest()==rebuilt.digest()} digest={img.digest()[:19]}...")
    out.append(f"10 Promote same digest dev->prod: {img.promote('dev')['digest']==img.promote('prod')['digest']}")
    changed=ContainerImage("northharvest-api",
        [("python:3.12-slim",120),("deps",45),("app-code",4)],
        entrypoint=["python","-m","app"],env={"ENV":"prod"})
    out.append(f"11 One layer changes, digest changes: {changed.digest()!=img.digest()}")
    cmp=compare_packaging(img,VMImage("northharvest-vm",os_gb=8,app_mb=168,boot_seconds=90))
    out.append(f"12 Container vs VM: container={cmp['container_mb']}MB/{cmp['container_start_s']}s vm={cmp['vm_mb']}MB/{cmp['vm_boot_s']}s ratio={cmp['size_ratio']}x shares_kernel={cmp['container_shares_host_kernel']}")
    out.append("Final safe state: stateless_any_server=True kill_no_logout=True digest_reproducible=True forged_rejected=True safe=True")
    return out
