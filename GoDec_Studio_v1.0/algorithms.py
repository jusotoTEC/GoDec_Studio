"""GoDec methods in manuscript order. All inputs float64, real."""
import numpy as np
from scipy import linalg as la
from time import perf_counter

METHODS = ('SVD','rSVD','BRP','LS','FP','QR')
VARIANTS = tuple(m+'-'+s for m in METHODS for s in ('H','S'))

def qr(A):
    return la.qr(A,mode='economic',check_finite=False)[0]

def fast_pinv(M, eps=1e-8):
    # Numerical rank from singular values; Gram matrices can lose accuracy.
    s=la.svdvals(M,check_finite=False)
    if not s.size or s[0]==0: return np.zeros(M.T.shape)
    positive=s[s>max(M.shape)*np.finfo(M.dtype).eps*s[0]]
    if not positive.size: return np.zeros(M.T.shape)
    alpha=0. if len(positive)==min(M.shape) else .5*np.sqrt(eps)*positive[-1]**3/np.sqrt(np.sum((positive[-1]/positive)**6))
    # Stable spectral evaluation of the same Tikhonov operator if Gram is ill-conditioned.
    if positive[-1]/s[0]<np.sqrt(np.finfo(float).eps) or len(positive)<min(M.shape):
        u,d,v=la.svd(M,full_matrices=False,check_finite=False)
        w=np.zeros_like(d); ok=d>max(M.shape)*np.finfo(float).eps*d[0]
        if alpha>0: w=d/(d*d+alpha)
        else: w[ok]=1/d[ok]
        return (v.T*w)@u.T
    if M.shape[0]>=M.shape[1]:
        G=M.T@M; G.flat[::G.shape[0]+1]+=alpha
        return la.solve(G,M.T,assume_a='pos',check_finite=False)
    G=M@M.T; G.flat[::G.shape[0]+1]+=alpha
    return la.solve(G,M,assume_a='pos',check_finite=False).T

def lowrank(B,r,method,rng,Y=None,oversampling=10,q_rsvd=2,q_brp=3,eps=1e-8):
    if method=='SVD':
        u,s,v=la.svd(B,full_matrices=False,check_finite=False); L=(u[:,:r]*s[:r])@v[:r]
    elif method=='rSVD':
        ell=min(r+oversampling,min(B.shape)); Q=qr(B@rng.standard_normal((B.shape[1],ell)))
        for _ in range(q_rsvd): Q=qr(B@qr(B.T@Q))
        u,s,v=la.svd(Q.T@B,full_matrices=False,check_finite=False); L=((Q@u[:,:r])*s[:r])@v[:r]
    elif method=='BRP':
        Z=rng.standard_normal((B.shape[1],r))
        for _ in range(q_brp):
            Z=B.T@(B@Z)
            scale=la.norm(Z)
            if scale: Z/=scale # scalar scaling preserves span, no intermediate QR
        Q=qr(Z); L=(B@Q)@Q.T
    elif method in ('LS','FP','QR'):
        if Y is None: Y=rng.standard_normal((r,B.shape[1]))
        if method=='LS':
            # SVD-based pseudoinverses of thin factors, not B.
            X=B@la.pinv(Y,check_finite=False); Y=la.pinv(X,check_finite=False)@B
        elif method=='FP':
            X=B@fast_pinv(Y,eps); Y=fast_pinv(X,eps)@B
        else:
            Z=B@Y.T
            Q,R=la.qr(Z,mode='economic',check_finite=False)
            # If rank deficient, project onto its numerical column space only.
            if np.linalg.matrix_rank(R)<r: Q=la.orth(Z)
            X=Q; Y=Q.T@B
        L=X@Y
    else: raise ValueError(method)
    return L,Y

def threshold(R,c,kind):
    if not 0<=c<=R.size: raise ValueError('Invalid cardinality')
    if c==0: return np.zeros_like(R)
    if c==R.size: return R.copy()
    a=np.abs(R).ravel(); flat=R.ravel()
    if kind=='H':
        idx=np.argpartition(a,-c)[-c:]; out=np.zeros(R.size,dtype=R.dtype); out[idx]=flat[idx]; return out.reshape(R.shape)
    d=np.partition(a,(R.size-c-1,R.size-c)); lam=(d[R.size-c-1]+d[R.size-c])/2
    return np.sign(R)*np.maximum(np.abs(R)-lam,0.)

def godec(A,r,c,method,kind,seed=42,tol=1e-8,iterations=100,fixed=False,callback=None,**kw):
    rng=np.random.default_rng(seed); Y=rng.standard_normal((r,A.shape[1])) if method in ('LS','FP','QR') else None
    S=np.zeros_like(A); norm2=float(np.vdot(A,A)); prev=None; hist=[]; t0=perf_counter()
    for k in range(1,iterations+1):
        ti=perf_counter(); B=A-S; L,Y=lowrank(B,r,method,rng,Y,**kw); del B
        R=A-L; S=threshold(R,c,kind); R-=S
        F=float(np.vdot(R,R)); eta=F/norm2 if norm2 else 0.; delta=abs(eta-prev) if prev is not None else np.nan
        hist.append(dict(iteration=k,eta=eta,F=F,delta=delta,elapsed=perf_counter()-t0,step_time=perf_counter()-ti,rho=np.count_nonzero(S)/A.size))
        if callback is not None:
            ct=perf_counter(); callback(hist[-1]); t0+=perf_counter()-ct
        if not fixed and prev is not None and delta<tol: break
        prev=eta
    return L,S,R,hist
