import pytest
from stateless_containers.core import *
from stateless_containers.scenario import run
SECRET=b"test-secret"
def stateful_pair():
    a,b=StatefulServer("web-1"),StatefulServer("web-2"); a.login("u1"); return a,b
def stateless_pair():
    store=SharedSessionStore(); store.put("u1",{"user":"u1"})
    return store,StatelessServer("api-1",store=store),StatelessServer("api-2",store=store)
def image(app_mb=3):
    return ContainerImage("api",[("base",120),("deps",45),("app",app_mb)],
                          entrypoint=["python","-m","app"],env={"ENV":"prod"})

def test_stateful_home_server_ok():
    a,_=stateful_pair(); assert a.handle("u1")=="web-1:ok:u1"
def test_stateful_other_server_random_logout():
    _,b=stateful_pair()
    with pytest.raises(RoutingError,match="not_on_this_server"): b.handle("u1")
def test_stateful_round_robin_alternates_ok_and_rejected():
    a,b=stateful_pair(); lb=LoadBalancer([a,b]); seen=[]
    for _ in range(4):
        try: seen.append("ok"); lb.route("u1")
        except RoutingError: seen[-1]="rejected"
    assert seen.count("ok")==2 and seen.count("rejected")==2
def test_sticky_pins_to_one_server():
    a,b=stateful_pair(); lb=LoadBalancer([a,b],sticky=True)
    assert lb.route("u1")==lb.route("u1")
def test_sticky_dies_with_server_and_session():
    a,b=stateful_pair(); lb=LoadBalancer([a,b],sticky=True); lb.route("u1"); a.kill()
    with pytest.raises(RoutingError): lb.route("u1")
def test_stateless_any_server_shared_store():
    _,s1,s2=stateless_pair()
    assert s1.handle("u1").endswith("ok:u1") and s2.handle("u1").endswith("ok:u1")
def test_stateless_kill_one_no_logout():
    _,s1,s2=stateless_pair(); lb=LoadBalancer([s1,s2]); s1.kill()
    assert all("api-2" in lb.route("u1") for _ in range(3))
def test_stateless_add_and_remove_servers_freely():
    store,s1,s2=stateless_pair(); lb=LoadBalancer([s1,s2])
    lb.add(StatelessServer("api-3",store=store)); lb.remove(s1); lb.remove(s2)
    assert lb.route("u1").startswith("api-3")
def test_stateless_logout_is_store_delete_everywhere():
    store,s1,s2=stateless_pair(); assert store.delete("u1")
    for s in (s1,s2):
        with pytest.raises(RoutingError,match="not_found"): s.handle("u1")
def test_signed_token_any_server_no_lookup():
    t=sign_claim("u1",SECRET)
    for name in ("jwt-1","jwt-2"):
        assert StatelessServer(name,secret=SECRET).handle(t).endswith("ok:u1")
def test_forged_token_rejected_everywhere():
    for name in ("jwt-1","jwt-2"):
        with pytest.raises(RoutingError,match="token_invalid"):
            StatelessServer(name,secret=SECRET).handle("u1.forged")
def test_no_healthy_servers_is_explicit():
    _,s1,_=stateless_pair(); s1.kill()
    with pytest.raises(RoutingError,match="no_healthy"): LoadBalancer([s1]).route("u1")
def test_container_digest_reproducible():
    assert image().digest()==image().digest()
    assert image().digest().startswith("sha256:")
def test_container_digest_changes_with_layer():
    assert image().digest()!=image(app_mb=4).digest()
def test_container_digest_changes_with_env():
    other=ContainerImage("api",[("base",120),("deps",45),("app",3)],
                         entrypoint=["python","-m","app"],env={"ENV":"dev"})
    assert other.digest()!=image().digest()
def test_container_promote_same_digest_no_rebuild():
    img=image(); assert img.promote("dev")["digest"]==img.promote("prod")["digest"]==img.digest()
def test_container_size_is_layers_only():
    assert image().size_mb()==168
def test_vm_carries_whole_os_and_boots_slower():
    cmp=compare_packaging(image(),VMImage("vm",os_gb=8,app_mb=168,boot_seconds=90))
    assert cmp["vm_mb"]>cmp["container_mb"]*10
    assert cmp["vm_boot_s"]>cmp["container_start_s"]
    assert cmp["container_shares_host_kernel"] and cmp["vm_has_own_kernel"]
def test_empty_image_rejected():
    with pytest.raises(RoutingError): ContainerImage("x",[],entrypoint=["run"])
def test_demo_scenario_safe_end_state():
    lines=run(); assert lines[-1].endswith("safe=True")
    assert any("random logout" in x for x in lines)
