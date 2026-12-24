import unittest,sys,tempfile
from pathlib import Path
import duckdb
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import episodes
from stream import window,lossy
from spatial import moran
from networks import physical_name

class Checks(unittest.TestCase):
    def test_strict_temporal_order(self):
        def lagged(hours):
            arr=np.zeros((1,24,1),dtype=float)
            arr[:,hours,:]=1.
            return [x[:,:,0] for x in (arr,episodes.earlier_hour(arr,1),episodes.earlier_hour(arr,2))]
        a,b=lagged([5]),lagged([7])
        f,r,c=episodes.event_pair(a,b)
        self.assertTrue(c[0,7] and f[0,7] and not r[0,7])
        self.assertFalse(episodes.event_pair(b,b)[0].any())
        self.assertFalse(f[0,8])
        self.assertFalse(c[0,5])
        a[1][0,7]=np.nan
        self.assertFalse(episodes.event_pair(a,b)[2][0,7])
    def test_history_excludes_current_and_unobserved_month(self):
        with tempfile.TemporaryDirectory() as tmp:
            con=duckdb.connect()
            old=episodes.DATA
            try:
                episodes.DATA=Path(tmp)
                src=Path(tmp)/'fixture.parquet'
                con.execute("""COPY (select * from (values (date '2026-03-02',8,'A',100),
                  (date '2026-03-03',8,'A',100),(date '2026-03-04',8,'A',100),
                  (date '2026-03-05',8,'A',130),(date '2026-03-06',8,'A',131),
                  (date '2026-05-05',8,'A',999)) t(service_date,source_hour,station,origin_count))
                  TO ? (FORMAT PARQUET)""",[str(src)])
                episodes.prepare(con,[src])
                rows=con.sql("select n_history,baseline_median,high_flag from labels order by service_date").fetchall()
                self.assertEqual(rows[-3:],[(3,100.,False),(4,100.,True),(0,None,None)])
            finally:
                episodes.DATA=old
                con.close()
    def test_stream_gap(self):
        records=[(i,np.arange(2),np.array([0,1]),None) for i in list(range(65))+list(range(180,250))]
        for method in ('raw','minute','tiered'):
            a,_,_=window(records,2,method)
            np.testing.assert_array_equal(a,np.full((17,2),60.))
    def test_loss_bound(self):
        x=[0,1,1,2,0,0,3,4,0,4,4]
        for n in [2,5,7]:
            counts,_,_=lossy(x,n)
            for i in set(x):
                self.assertTrue(0<=x.count(i)-counts.get(i,0)<=len(x)//n)
    def test_physical_and_moran(self):
        self.assertEqual(physical_name('Y板橋'),physical_name('BL板橋'))
        self.assertAlmostEqual(moran(np.array([0.,0.,1.,1.]),np.array([[1],[0],[3],[2]])),1.)

if __name__=='__main__':unittest.main()
