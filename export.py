import json
import sys
from pathlib import Path

if sys.argv[1] == "download":
    import urllib.request as web
    repo = "brjapon/iris-dt"
    with web.urlopen("https://huggingface.co/api/models/" + repo, timeout=60) as r:
        info = json.load(r)
    files = [x["rfilename"] for x in info["siblings"]]
    file = next(f for f in ("sklearn_model.joblib", "iris_dt.joblib", *files)
                if f in files and f.endswith(".joblib"))
    url = f'https://huggingface.co/{repo}/resolve/{info["sha"]}/{file}'
    with web.urlopen(url, timeout=60) as r:
        Path("model.joblib").write_bytes(r.read())
    Path("source").write_text(url)
    print(url)
    sys.exit()

from sklearn.datasets import load_iris
from sklearn.tree import DecisionTreeClassifier
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler

X, y = load_iris(return_X_y=True)
if sys.argv[1] == "scaled-fixture":
    model = make_pipeline(StandardScaler(), DecisionTreeClassifier(random_state=42)).fit(X, y)
    source = "LOCAL SCALED FIXTURE"
elif sys.argv[1] == "fixture":
    model = DecisionTreeClassifier(random_state=42).fit(X, y)
    source = "LOCAL TEST FIXTURE"
elif sys.argv[1] == "convert":
    import joblib
    model = joblib.load("model.joblib")
    source = Path("source").read_text()
else:
    raise ValueError("use download, convert or fixture")
original = model
mean, scale = [0.0]*4, [1.0]*4
if isinstance(model, Pipeline):
    print("Pipeline:", model.steps)
    for _, step in model.steps[:-1]:
        if not isinstance(step, StandardScaler):
            raise TypeError(f"Unsupported preprocessing: {step!r}")
        if step.with_mean:
            mean = [m + s*v for m, s, v in zip(mean, scale, step.mean_)]
        if step.with_std:
            scale = [s*v for s, v in zip(scale, step.scale_)]
    model = model.steps[-1][1]
if not isinstance(model, DecisionTreeClassifier):
    raise TypeError(f"Expected a decision tree, got {type(model)}")
assert model.n_features_in_ == 4 and len(model.classes_) == 3
t = model.tree_
nodes = [[int(t.feature[i]), float(t.threshold[i]), int(t.children_left[i]),
          int(t.children_right[i]), int(t.value[i].argmax())]
         for i in range(t.node_count)]
Path("tree.json").write_text(json.dumps(dict(source=source, nodes=nodes, mean=mean, scale=scale)))
from app import predict
assert all(model.classes_[predict(row)] == expected
           for row, expected in zip(X.astype("float32"), original.predict(X.astype("float32").astype("float64"))))
print("150/150 Iris predictions match")
