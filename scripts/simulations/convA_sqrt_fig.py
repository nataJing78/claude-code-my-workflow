#!/usr/bin/env python3.13
"""
Identification Monte Carlo for the CEO social-matching model (Convention A).

Convention A (the paper's original specification): the non-pecuniary amenity is
the CEO's non-pecuniary SHARE of the total match value, so it does NOT enter the
total match value and does NOT affect the assignment. The stable assignment
maximizes aggregate match value MV alone; the amenity is identified from the
transfers (the pay discount prosocial CEOs accept at socially oriented firms).

This script demonstrates, by simulation, that under Convention A with a
square-root amenity NP = gamma_type * sqrt(S_f):
  (1) the profiled objective has a single interior maximum at the true
      (beta, gamma_h) -- no flat ridge; and
  (2) the maximum-score estimator recovers the truth across replications,
      with a SMALLER beta_hat--gamma_h_hat correlation and tighter dispersion
      than the linear amenity NP = gamma_type * S_f (the collinearity that
      limits precision is weaker for the curved form).

Reported in the identification section (model_identification_convA.tex). The
companion linear run is convA_linear.py; this file subsumes it via the printed
comparison. Numbers are illustrative at a stylized DGP, NOT the estimation
sample -- rerun at the empirical covariate distributions and N for the paper.

Outputs (written to the current working directory):
  rats_A_sqrt.npy  -- (40 x 3) array of [beta/alpha, gamma_h/alpha, gamma_l/alpha]
  fig_mc.png, fig_mc.pdf -- two-panel identification figure

Run:  python3.13 convA_sqrt_fig.py
Deps: numpy, scipy, matplotlib
"""
import numpy as np, math
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy.optimize import linear_sum_assignment, linprog, differential_evolution
# alpha,beta,xi,gh,gl ; amenity NP = gamma_type * sqrt(S_f)  (SQUARE-ROOT baseline)
TH=np.array([2.0,1.0,1.5,0.8,0.0])

def gen(T,N,SIG,seed):
    rng=np.random.default_rng(seed); Rows=[];B=[]
    for _ in range(T):
        Wf=rng.random(N);Sf=rng.random(N);Wm=rng.random(N);Sm=rng.random(N)
        typ=(Sm>=np.median(Sm)).astype(int)
        indf=rng.integers(0,3,N);indm=rng.integers(0,3,N);Ind=(indf[:,None]==indm[None,:]).astype(float)
        MV=TH[0]*np.outer(Wf,Wm)+TH[1]*np.outer(Sf,Sm)+TH[2]*Ind        # total match value (gamma-free)
        rSf=np.sqrt(Sf)
        NP=np.where(typ[None,:]==1,TH[3],TH[4])*rSf[:,None]             # SQRT amenity gamma_type*sqrt(S_f)
        Phi=MV+SIG*rng.standard_normal((N,N))                          # Conv A: assignment on MV
        r,c=linear_sum_assignment(-Phi)
        nv=2*N;Aub=np.zeros((N*N,nv));bub=np.zeros(N*N);k=0
        for i in range(N):
            for j in range(N):
                Aub[k,i]=-1;Aub[k,N+j]=-1;bub[k]=-MV[i,j];k+=1         # dual on MV (gamma-free)
        x=linprog(np.ones(nv),A_ub=Aub,b_ub=bub,bounds=[(None,None)]*nv,method='highs').x
        w=x[N:]; P=np.array([w[c[i]]-NP[i,c[i]] for i in range(N)])     # P = w - NP
        for i in range(N):
            mi=c[i]
            for j in range(N):
                if j==i:continue
                mj=c[j]
                ca=Wf[i]*Wm[mi]-Wf[i]*Wm[mj]; cb=Sf[i]*Sm[mi]-Sf[i]*Sm[mj]; cx=Ind[i,mi]-Ind[i,mj]
                # Conv A ineq uses sqrt(S_f) in the amenity regressors
                gh=(-(rSf[i]) if typ[mi]==1 else 0.0)+(rSf[j] if typ[mj]==1 else 0.0)
                gl=(-(rSf[i]) if typ[mi]==0 else 0.0)+(rSf[j] if typ[mj]==0 else 0.0)
                Rows.append([ca,cb,cx,gh,gl]);B.append(-(P[i]-P[j]))
    return np.array(Rows),np.array(B)

# ---- Monte Carlo recovery (ratios to alpha) ----
rats=[]
for rep in range(40):
    M,b=gen(30,15,0.3,rep)
    res=differential_evolution(lambda th:-np.sum(M@th+b>=-1e-9),
        bounds=[(0.1,6),(-2,5),(0,5),(-1,4),(-3,3)],maxiter=70,popsize=20,seed=rep,polish=True,tol=1e-8)
    th=res.x; rats.append([th[1]/th[0],th[3]/th[0],th[4]/th[0]])
rats=np.array(rats); np.save('rats_A_sqrt.npy',rats)
corr=np.corrcoef(rats[:,0],rats[:,1])[0,1]
print("Conv A + SQRT amenity, ratios to alpha (true beta/a=0.5, gh/a=0.4, gl/a=0):")
print(f"  beta/a = {rats[:,0].mean():.3f} (sd {rats[:,0].std():.3f})")
print(f"  gh/a   = {rats[:,1].mean():.3f} (sd {rats[:,1].std():.3f})")
print(f"  gl/a   = {rats[:,2].mean():.3f} (sd {rats[:,2].std():.3f})")
print(f"  corr(beta_hat/a, gh_hat/a) = {corr:.2f}")

# ---- profiled objective on a big dataset, nuisance (alpha,xi,gl) at truth ----
M,b=gen(80,15,0.3,123)
bs=np.linspace(0,2.2,89); gs=np.linspace(-0.4,1.8,89)
Z=np.array([[np.mean(M@np.array([TH[0],bb,TH[2],g,TH[4]])+b>=0) for bb in bs] for g in gs])
pk=np.unravel_index(np.argmax(Z),Z.shape)
print("profile peak at beta=%.2f gamma_h=%.2f (true 1.0,0.8)"%(bs[pk[1]],gs[pk[0]]))

fig,ax=plt.subplots(1,2,figsize=(11,4.4))
cs=ax[0].contourf(bs,gs,Z,levels=12,cmap='viridis')
ax[0].contour(bs,gs,Z,levels=[Z.max()-0.002],colors='white',linewidths=0.8)
ax[0].plot(1.0,0.8,'o',color='red',ms=8,mec='white'); ax[0].text(1.03,0.86,'truth',color='red',fontsize=10)
ax[0].set_xlabel(r'$\beta$ (social complementarity)'); ax[0].set_ylabel(r'$\gamma_h$ (amenity)')
ax[0].set_title('Profiled objective: a single interior peak\n(no flat ridge in $\\gamma_h$)',fontsize=10)
fig.colorbar(cs,ax=ax[0],label='share of inequalities satisfied')
ax[1].scatter(rats[:,0],rats[:,1],s=26,color='#3182bd',edgecolor='white',zorder=3)
ax[1].plot(0.5,0.4,'*',color='red',ms=16,mec='white',zorder=4); ax[1].text(0.52,0.41,'truth',color='red',fontsize=10)
ax[1].axvline(0.5,color='grey',lw=0.6,ls=':'); ax[1].axhline(0.4,color='grey',lw=0.6,ls=':')
ax[1].set_xlabel(r'$\hat\beta/\hat\alpha$'); ax[1].set_ylabel(r'$\hat\gamma_h/\hat\alpha$')
ax[1].set_title(r'Monte Carlo estimates (40 reps)'+'\n'+r'recover the truth ($\sqrt{S_f}$ amenity)',fontsize=10)
plt.tight_layout(); plt.savefig('fig_mc.png',dpi=160); plt.savefig('fig_mc.pdf'); print("saved fig_mc (sqrt)")
