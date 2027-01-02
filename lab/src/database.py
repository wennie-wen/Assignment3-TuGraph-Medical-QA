import os, getpass, json, urllib.request


class Graph:
    def __init__(self):
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.headers = {"Content-Type": "application/json"}
        user = os.environ.get("TUGRAPH_USER", "admin")
        password = os.environ.get("TUGRAPH_PASSWORD") or getpass.getpass("TuGraph local password: ")
        self.headers["Authorization"] = (
            "Bearer " + self.post("login", dict(user=user, password=password))["jwt"]
        )

    def post(self, path, data):
        req = urllib.request.Request(
            "http://127.0.0.1:7070/" + path, data=json.dumps(data).encode(), headers=self.headers
        )
        with self.opener.open(req, timeout=10) as f:
            return json.load(f)

    def query(self, s):
        return self.post("cypher", dict(graph="medical", script=s))["result"]
