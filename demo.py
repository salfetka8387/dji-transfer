"""Read-only demonstration with generated rows. No card scan, user files, API or queue worker."""
import datetime
from http.server import ThreadingHTTPServer
from server import Handler, WEB, TOKEN

GB = 1_000_000_000


def example():
    items, records = [], {}
    for i in range(24):
        group, k = divmod(i, 6)
        day = f"2024-04-{group+1:02}"
        stem = f"CAM_{day.replace('-', '')}{9+k:02}1500_{i+1:04}_D"
        photo = k == 5 and group < 3
        ext = "JPG" if photo else ("OSV" if i % 2 == 0 else "MP4")
        states = {"sddemo": "yes"}
        if i < 20:
            states["tg"] = "confirmed"
        if 6 <= i < 12 or 16 <= i < 21:
            states["mac"] = "yes"
        if i < 6:
            del states["sddemo"]
        size = 8_000_000 if photo else 9 * GB
        name = stem + "." + ext
        locations = list(states)
        details = [dict(name=name, places=locations, paths={}, remoteComplete="tg" in states, receiptChecked="tg" in states,
                        parts=3 if "tg" in states and not photo else int("tg" in states),
                        size=size if photo else size - 250_000_000)]
        if not photo:
            details.append(dict(name=stem+".LRF", places=locations, paths={}, size=250_000_000,
                                remoteComplete="tg" in states, receiptChecked="tg" in states, parts=int("tg" in states)))
        items.append(dict(id=str(i), day=day, name=name, trip="North Coast", details=details,
                          size=size, typ=ext, photo=photo, states=states, new=i>=21,
                          canUpload="mac" in states, canRestore="tg" in states))
        if group == 3:
            phase = ["received","received","sending","queued","copying","planned"][k]
            records[str(i)] = dict(state=phase, sent=k<2)
    def step(at, speed):
        return dict(at=at, speed=speed, left=54*GB-at, eta=(54*GB-at)//speed)
    now = int(datetime.datetime.now().timestamp())
    live = dict(count=6, delivered=2, sent=2, total=54*GB, confirmed=18*GB, pending=8,
                pendingSend=6, waitingCheck=2, received=8, documents=24, records=records,
                timestamp=now, reading=items[22]["name"], sending=items[20]["name"]+".zip.002",
                partSize=3_800_000_000, partPos=1_950_000_000, partCount=3, active=True,
                mac=step(40*GB, 64_000_000), telegram=step(24*GB, 18_000_000),
                daily=[dict(day=day, count=6, submitted=4, prepared=4, delivered=2, sent=2,
                            at=24*GB, size=54*GB, left=30*GB, confirmed=18*GB)])
    job=dict(id="example",action="archive",live=live,state="waiting",wait={"stage":"ordered"})
    return dict(items=items,jobs=[job],telegram="start",estimates={},connection=0,ready=True,
                drives={"sddemo":dict(total=256*GB,free=110*GB,name="CAMERA")},
                mac=dict(total=512*GB,free=208*GB),root="~/Movies/DJI",remoteBytes=sum(
                    r["size"] for r in items if r["states"].get("tg")),release="demo")


class Demo(Handler):
    def do_GET(self):
        if self.path == "/state" and self.access():
            return self.reply(example())
        super().do_GET()

    def do_POST(self):
        self.reply({"error":"Демонстрация только для просмотра"}, code=403 if not self.access() else 400)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1",17847), Demo) as server:
        server.origin = "http://127.0.0.1:17847"
        print(server.origin, flush=True)
        server.serve_forever()
