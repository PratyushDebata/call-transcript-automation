import os, json

root = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'outputs', 'accounts')
listing = []
for dp, ds, fs in os.walk(root):
    for f in fs:
        listing.append(os.path.join(dp, f))
out = {'files': listing}
with open(os.path.join(root, 'listing.json'), 'w') as wf:
    json.dump(out, wf, indent=2)
print(json.dumps(out, indent=2))
