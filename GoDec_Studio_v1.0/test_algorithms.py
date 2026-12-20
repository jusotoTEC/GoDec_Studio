import unittest,numpy as np
from algorithms import *
class TestAlgorithms(unittest.TestCase):
 def test_lowrank(self):
    rng=np.random.default_rng(18); B=rng.normal(size=(35,4))@rng.normal(size=(4,19));
    for m in METHODS:
        L,Y=lowrank(B,4,m,np.random.default_rng(42)); self.assertLessEqual(np.linalg.matrix_rank(L,tol=1e-9),4,m); self.assertLess(np.linalg.norm(B-L)/np.linalg.norm(B),1e-8,m)
 def test_thresholds(self):
    R=np.array([[1.,-3.,2.],[2.,0.,4.]])
    for c in range(R.size+1):
        for s in ('H','S'):
            S=threshold(R,c,s); self.assertLessEqual(np.count_nonzero(S),c)
            if c==0:self.assertFalse(S.any())
            if c==R.size:np.testing.assert_array_equal(R,S)
    np.testing.assert_array_equal(threshold(R,2,'H'),[[0,-3,0],[0,0,4]])
    np.testing.assert_array_equal(threshold(R,2,'S'),[[0,-.5,0],[0,0,1.5]])
 def test_fast_pinv(self):
    rng=np.random.default_rng(2)
    for M in (rng.normal(size=(25,4)),rng.normal(size=(4,25)),np.zeros((5,3))):np.testing.assert_allclose(fast_pinv(M),np.linalg.pinv(M),atol=1e-10)
    M=np.diag([2.,1.,0.]); P=fast_pinv(M); self.assertTrue(np.isfinite(P).all()); self.assertLess(np.linalg.norm(P-np.linalg.pinv(M)),1e-3)
 def test_variants(self):
    A=np.random.default_rng(12).normal(size=(40,20));
    for v in VARIANTS:
        m,s=v.split('-'); L,S,N,h=godec(A,4,80,m,s,iterations=4,seed=2); np.testing.assert_allclose(A,L+S+N,atol=1e-12); self.assertLessEqual(np.count_nonzero(S),80); self.assertLessEqual(np.linalg.matrix_rank(L,tol=1e-9),4); self.assertEqual(len(h),4); self.assertAlmostEqual(h[-1]['eta'],np.linalg.norm(N)**2/np.linalg.norm(A)**2)
if __name__=='__main__':unittest.main()
