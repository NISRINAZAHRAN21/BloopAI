import argparse
from src.auto_indexer import sync
def main():
    parser=argparse.ArgumentParser(description="Pelajari sumber BloopAI.")
    parser.add_argument("--force",action="store_true")
    a=parser.parse_args()
    store,m=sync(a.force)
    print(f"{store.count} bagian teks siap. Sumber dipelajari: {m.get('learned',0)}; dipakai ulang: {m.get('reused',0)}.")
    for source,error in m.get("errors",{}).items(): print(source,error)
    return 1 if m.get("errors") else 0
if __name__=="__main__":
    raise SystemExit(main())
