"""Stateful vs stateless request routing and container-image manifests.

Teaching model, deterministic and offline: a tiny load balancer routes
requests round-robin (or sticky), servers keep sessions in local memory
(stateful) or read a shared store / verify a signed token (stateless).
Containers are modelled as a content-addressed manifest of layers.
"""
import hashlib, hmac, json

__all__=["RoutingError","StatefulServer","SharedSessionStore","StatelessServer",
"LoadBalancer","sign_claim","verify_claim","ContainerImage","VMImage",
"compare_packaging"]

class RoutingError(Exception):
    """Stable reason, e.g. 'session_not_on_this_server' (the random logout)."""

class StatefulServer:
    """Session lives in THIS server's memory only."""
    def __init__(self,name): self.name=name; self.sessions={}; self.alive=True
    def login(self,user): self.sessions[user]={"user":user,"cart":[]}; return self.name
    def handle(self,user):
        if not self.alive: raise RoutingError("server_down")
        if user not in self.sessions:
            raise RoutingError("session_not_on_this_server")  # looks like a logout
        return f"{self.name}:ok:{user}"
    def kill(self): self.alive=False; self.sessions.clear()  # state dies with it

class SharedSessionStore:
    """The Redis-shaped answer: state lives outside every app server."""
    def __init__(self): self.rows={}
    def put(self,user,data): self.rows[user]=dict(data)
    def get(self,user):
        if user not in self.rows: raise RoutingError("session_not_found")
        return dict(self.rows[user])
    def delete(self,user): return self.rows.pop(user,None) is not None

def sign_claim(user,secret: bytes):
    sig=hmac.new(secret,user.encode(),hashlib.sha256).hexdigest()[:32]
    return f"{user}.{sig}"
def verify_claim(token,secret: bytes):
    user,_,sig=token.partition(".")
    expected=hmac.new(secret,user.encode(),hashlib.sha256).hexdigest()[:32]
    if not user or not hmac.compare_digest(expected,sig):
        raise RoutingError("token_invalid")
    return user

class StatelessServer:
    """No local session memory: shared store lookup OR signed-token check,
    so ANY healthy server can answer ANY request."""
    def __init__(self,name,store=None,secret=None):
        self.name=name; self.store=store; self.secret=secret; self.alive=True
    def handle(self,credential):
        if not self.alive: raise RoutingError("server_down")
        if self.secret is not None: user=verify_claim(credential,self.secret)
        else: user=self.store.get(credential)["user"]
        return f"{self.name}:ok:{user}"
    def kill(self): self.alive=False  # nothing of value is lost

class LoadBalancer:
    """Round-robin by default; sticky pins a user to one server (a patch
    for stateful apps that breaks when that server dies or load skews)."""
    def __init__(self,servers,sticky=False):
        self.servers=list(servers); self.sticky=sticky; self._i=0; self._pins={}
    def add(self,server): self.servers.append(server)
    def remove(self,server): self.servers.remove(server)
    def healthy(self): return [s for s in self.servers if s.alive]
    def pick(self,user):
        pool=self.healthy()
        if not pool: raise RoutingError("no_healthy_servers")
        if self.sticky:
            pinned=self._pins.get(user)
            if pinned in pool: return pinned
            chosen=pool[self._i%len(pool)]; self._i+=1; self._pins[user]=chosen
            return chosen
        chosen=pool[self._i%len(pool)]; self._i+=1; return chosen
    def route(self,user,credential=None):
        return self.pick(user).handle(credential if credential is not None else user)

class ContainerImage:
    """Build once, run anywhere: ordered layers + config, content-addressed
    by a SHA-256 digest of the canonical manifest. Same inputs -> same
    digest, so the exact image tested in dev is promoted to prod."""
    def __init__(self,name,layers,entrypoint,env=None):
        if not layers: raise RoutingError("image_needs_layers")
        self.name=name; self.layers=list(layers); self.entrypoint=entrypoint
        self.env=dict(env or {})
    def manifest(self):
        return {"name":self.name,"layers":self.layers,
                "entrypoint":self.entrypoint,"env":self.env}
    def digest(self):
        canonical=json.dumps(self.manifest(),sort_keys=True,separators=(",",":"))
        return "sha256:"+hashlib.sha256(canonical.encode()).hexdigest()
    def size_mb(self): return sum(size for _,size in self.layers)
    def promote(self,environment):
        """Promotion moves the digest, never rebuilds: returns a pin record."""
        return {"environment":environment,"image":self.name,"digest":self.digest()}

class VMImage:
    """A VM image carries a whole guest OS: bigger, slower to boot, and it
    reserves its own kernel/memory instead of sharing the host kernel."""
    def __init__(self,name,os_gb,app_mb,boot_seconds):
        self.name=name; self.os_gb=os_gb; self.app_mb=app_mb
        self.boot_seconds=boot_seconds
    def size_mb(self): return int(self.os_gb*1024)+self.app_mb

def compare_packaging(image: ContainerImage, vm: VMImage, container_start_seconds=2):
    return {"container_mb":image.size_mb(),"vm_mb":vm.size_mb(),
            "container_start_s":container_start_seconds,"vm_boot_s":vm.boot_seconds,
            "container_shares_host_kernel":True,"vm_has_own_kernel":True,
            "size_ratio":round(vm.size_mb()/image.size_mb(),1)}
