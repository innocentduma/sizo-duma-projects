"""B) CANN: mu = exposure * mu_GLM * exp(NN). GLM frozen; output layer starts at zero."""
import itertools, copy
import numpy as np, pandas as pd, torch, torch.nn as nn
from common import *

a = args(); d, s = load(a); C = CFG["cann"]
torch.set_num_threads(CFG["torch_threads"])
epochs = CFG["smoke"]["max_epochs"] if a.smoke else C["max_epochs"]
bs = CFG["smoke"]["batch_size"] if a.smoke else C["batch_size"]

class Net(nn.Module):
    def __init__(self, cat_sizes, n_num):
        super().__init__()
        k = C["embedding_dim"]
        self.emb = nn.ModuleList([nn.Embedding(n, k) for n in cat_sizes])
        layers, w = [], k * len(cat_sizes) + n_num
        for h in C["hidden"]:
            layers += [nn.Linear(w, h), nn.Tanh()]; w = h
        out = nn.Linear(w, 1)
        nn.init.zeros_(out.weight); nn.init.zeros_(out.bias)
        self.net = nn.Sequential(*layers, out)
    def forward(self, xc, xn):
        z = [e(xc[:, i]) for i, e in enumerate(self.emb)] + [xn]
        return self.net(torch.cat(z, 1)).squeeze(1)

def nid(net, groups):
    """Neural Interaction Detection (Tsang et al. 2018): diagnostic only."""
    W = [m.weight.detach().abs() for m in net.net if isinstance(m, nn.Linear)]
    z = W[-1]
    for w in reversed(W[1:-1]):
        z = z @ w
    z, W1 = z.squeeze(0), W[0]
    per = {g: W1[:, ix].mean(1) for g, ix in groups.items()}
    return {(i, j): float((z * torch.minimum(per[i], per[j])).sum()) for i, j in itertools.combinations(groups, 2)}

corr, inter = [], []
for variant in CFG["validation"]["variants"]:
    feats = features(variant)
    cats = [c for c in feats if c in CATS]; nums = [c for c in feats if c not in CATS]
    for seed in CFG["validation"]["seeds"]:
        with timed(a, "03", f"{variant}_{seed}"):
            torch.manual_seed(seed); gen = torch.Generator().manual_seed(seed)
            fit, val, test = split(s, seed)
            dd, _ = impute(d, np.r_[fit, val])
            xc = torch.tensor(np.stack([pd.Categorical(dd[c], categories=LEVELS[c]).codes for c in cats], 1).astype("int64"))
            check(a, f"CANN no unseen category {variant} {seed}", bool((xc >= 0).all()))
            num = dd[nums].to_numpy("float32"); tr = np.r_[fit, val]
            num = torch.tensor((num - num[tr].mean(0)) / (num[tr].std(0) + 1e-9))
            glm_rate = np.load(a.work / f"glm_{variant}_{seed}.npy")
            off = torch.tensor(np.log(glm_rate * dd.exposure.to_numpy()), dtype=torch.float32)
            y = torch.tensor(dd.y.to_numpy("float32"))
            net = Net([len(LEVELS[c]) for c in cats], len(nums))
            with torch.no_grad():
                nn0 = net(xc[:1000], num[:1000])
                same = torch.exp(off[:1000] + nn0).numpy() - np.exp(off[:1000].numpy())
            check(a, f"CANN with NN=0 equals GLM {variant} {seed}", float(np.abs(same).max()) < 1e-6)
            opt = torch.optim.Adam(net.parameters(), lr=C["lr"])
            def loss(ix):
                eta = off[ix] + net(xc[ix], num[ix])
                return (torch.exp(eta) - y[ix] * eta).mean()
            vix, fix = torch.from_numpy(val), torch.from_numpy(fit)
            with torch.no_grad():
                best, state, wait = loss(vix).item(), copy.deepcopy(net.state_dict()), 0
            for _ in range(epochs):
                for b in fix[torch.randperm(len(fix), generator=gen)].split(bs):
                    opt.zero_grad(); loss(b).backward(); opt.step()
                with torch.no_grad():
                    v = loss(vix).item()
                if v < best - 1e-7:
                    best, state, wait = v, copy.deepcopy(net.state_dict()), 0
                else:
                    wait += 1
                    if wait >= C["patience"]:
                        break
            net.load_state_dict(state)
            with torch.no_grad():
                nnx = torch.cat([net(xc[i:i + 200000], num[i:i + 200000]) for i in range(0, len(dd), 200000)]).numpy()
            np.save(a.work / f"cann_{variant}_{seed}.npy", glm_rate * np.exp(nnx))
            c = np.exp(nnx[test])
            corr.append([variant, seed, c.mean(), c.std(), *np.quantile(c, [0, .01, .05, .5, .95, .99, 1]), float(np.mean(np.abs(c - 1) < 0.02))])
            k = C["embedding_dim"]
            groups = {n: list(range(i * k, (i + 1) * k)) for i, n in enumerate(cats)}
            groups |= {n: [k * len(cats) + i] for i, n in enumerate(nums)}
            for (i, j), v in nid(net, groups).items():
                inter.append([variant, seed, i, j, v])
pd.DataFrame(corr, columns="variant seed mean sd min p01 p05 p50 p95 p99 max share_within_2pct".split()).to_csv(a.out / "cann_correction.csv", index=False)
r = pd.DataFrame(inter, columns=["variant", "seed", "factor_1", "factor_2", "strength"])
r["rank"] = r.groupby(["variant", "seed"]).strength.rank(ascending=False)
r.groupby(["variant", "factor_1", "factor_2"], as_index=False)[["strength", "rank"]].mean().sort_values(["variant", "rank"]).to_csv(a.out / "cann_interaction_diagnostics.csv", index=False)
print("CANN done. Interaction diagnostics are proposals only; nothing is added automatically.")
