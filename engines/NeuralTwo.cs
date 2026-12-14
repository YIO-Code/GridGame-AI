using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

class Search {
    static double[] weights = new double[306], bias = new double[6], effects = new double[48];
    static int[] delta = {-12,12,-1,1,0};
    static int[] labels = {0,1,2,3,5};
    static bool[] wall = new bool[144];
    static int[] walls = new int[10];
    static int nw;
    static int bestAction, depth;
    static int penalty=int.Parse(Environment.GetEnvironmentVariable("DEATH_COST"));
    static int Cell(int raw) { return raw/10*12+raw%10+13; }
    static double Feature(int offset,int origin,int cell) {
        return weights[offset]+weights[offset+1]*(cell%12-origin%12)+weights[offset+2]*(cell/12-origin/12);
    }

    static bool Near(int p,int q) {int d=Math.Abs(p-q);return d==1||d==12;}
    static unsafe double Walk(int p,int* e,int n,int i,int* moved,double* probs,bool future,ref double risk) {
        if(!future){int k=i; while(k<n&&!Near(p,e[k])) k++; if(k==n)return 0;}
        if(i==n) return future ? Last(p,moved,n) : 0;
        int* dest=stackalloc int[5];
        double sum=0;
        for(int t=0;t<5;t++){
            int q=e[i]+delta[t];
            bool ok=!wall[q];
            for(int j=0;j<i && ok;j++) ok=moved[j]!=q;
            for(int j=i+1;j<n && ok;j++) ok=e[j]!=q;
            dest[t]=ok?q:0;
            if(ok) sum+=probs[i*5+t];
        }
        double v=0;
        for(int t=0;t<5;t++) if(dest[t]!=0){
            double w=probs[i*5+t]/sum;
            if(dest[t]==p) risk+=w;
            else {
                moved[i]=dest[t];
                double sub=0;
                v+=w*Walk(p,e,n,i+1,moved,probs,future,ref sub);
                risk+=w*sub;
            }
        }
        return v;
    }
    static unsafe double Last(int p,int* e,int n){
        int near=0;
        for(int i=0;i<n;i++) if(Near(p,e[i])) near++;
        // A single adjacent enemy can always be removed safely.
        if(near==1) return 1;
        if(near==0){
            for(int i=0;i<n;i++){
                int diff=e[i]-p;
                if(diff%12!=0 && e[i]/12!=p/12) continue;
                int d=Math.Sign(diff)*(diff%12==0?12:1);
                int q=p+d;
                while(q!=e[i]&&!wall[q]) q+=d;
                if(q==e[i]) return 1;
            }
            return 0;
        }
        return Solve(p,e,n,false,false);
    }
    static unsafe double Solve(int player,int* enemies,int count,bool future,bool root){
        double best = double.NegativeInfinity,early = double.NegativeInfinity;
        int* alive=stackalloc int[6];
        int* moved=stackalloc int[6];
        double* probs=stackalloc double[30];
        for(int a=0;a<8;a++) {
            int d=delta[a/2], pos=player, victim=-1;
            bool dead=false;
            if(a%2==0) {
                pos+=d;
                if(wall[pos]) continue;
                for(int j=0;j<count;j++) if(enemies[j]==pos) dead=true;
            } else {
                for(int q=player+d;!wall[q] && victim<0;q+=d)
                    for(int j=0;j<count;j++) if(enemies[j]==q) victim=j;
            }

            int n=0,last=-1;
            for(int i=0;i<count;i++) if(i!=victim){
                alive[n]=enemies[i];
                if(Near(pos,alive[n])) last=n;
                n++;
            }
            double risk=dead?1:0,tail=0;
            if(!dead && n>0 && (future || last>=0)){
                int j=0;
                for(int i=0;i<count;i++) if(i!=victim){
                    Predict(player,enemies,count,i,a,probs+j);j+=5;
                }
                // Later enemies cannot change immediate risk after the last adjacent one.
                // Keep all occupied cells in the legality checks.
                tail=Walk(pos,alive,n,0,moved,probs,future,ref risk);
            }
            double now=(victim>=0?1:0)-penalty*risk,score=now+tail;
            if(score>best+1e-12 || (Math.Abs(score-best)<=1e-12 && now>early+1e-12)){
                best=score; early=now;
                if(root) bestAction=a;
            }
        }
        return best;
    }
    
    static double[] w0=new double[816],b0=new double[16],w1=new double[192],b1=new double[12],w2=new double[72],b2=new double[6];
    static double[] start=new double[144*16],actW=new double[8*16];
    static void Prepare(){
        for(int x=13;x<=130;x++) for(int h=0;h<16;h++){
            double z=b0[h];
            for(int j=0;j<nw;j++){
                int k=(18+3*j)*16+h;
                z+=w0[k]+w0[k+16]*(walls[j]%12-x%12)+w0[k+32]*(walls[j]/12-x/12);
            }
            start[x*16+h]=z;
        }
        for(int a=0;a<8;a++)for(int h=0;h<16;h++)
            actW[a*16+h]=(a%2)*w0[768+h]+(a<4?(a<2?-1:1):0)*w0[784+h]+(a>=4?(a<6?-1:1):0)*w0[800+h];
    }
    static unsafe void Predict(int p,int* e,int n,int i,int a,double* prob){
        double* u=stackalloc double[16];double* v=stackalloc double[12];
        int x=e[i],r=x/12,c=x%12;
        for(int h=0;h<16;h++)u[h]=start[x*16+h]+actW[a*16+h];
        int slot=0;
        for(int j=0;j<=n;j++)if(j!=i){
            int y=j==n?p:e[j],off=j==n?240:slot;
            double dx=y%12-c,dy=y/12-r;
            for(int h=0;h<16;h++)u[h]+=w0[off+h]+dx*w0[off+h+16]+dy*w0[off+h+32];
            slot+=48;
        }
        for(int h=0;h<16;h++)if(u[h]<0)u[h]=0;
        for(int h=0;h<12;h++)v[h]=Math.Max(0,b1[h]+u[0]*w1[0+h]+u[1]*w1[12+h]+u[2]*w1[24+h]+u[3]*w1[36+h]+u[4]*w1[48+h]+u[5]*w1[60+h]+u[6]*w1[72+h]+u[7]*w1[84+h]+u[8]*w1[96+h]+u[9]*w1[108+h]+u[10]*w1[120+h]+u[11]*w1[132+h]+u[12]*w1[144+h]+u[13]*w1[156+h]+u[14]*w1[168+h]+u[15]*w1[180+h]);
        for(int t=0;t<5;t++){
            int h=labels[t];
            prob[t]=Math.Exp(b2[h]+v[0]*w2[0+h]+v[1]*w2[6+h]+v[2]*w2[12+h]+v[3]*w2[18+h]+v[4]*w2[24+h]+v[5]*w2[30+h]+v[6]*w2[36+h]+v[7]*w2[42+h]+v[8]*w2[48+h]+v[9]*w2[54+h]+v[10]*w2[60+h]+v[11]*w2[66+h]);
        }
    }
    static unsafe void Main(string[] args) { depth=int.Parse(args[0]);
        using(var f=new BinaryReader(File.OpenRead("mlp.bin")))
            foreach(double[] array in new double[][]{w0,b0,w1,b1,w2,b2})
                for(int i=0;i<array.Length;i++) array[i]=f.ReadDouble();
        string line;
        int[] cells=new int[6];
        while((line=Console.ReadLine())!=null) {
            int[] s=Array.ConvertAll(line.Split(' '),int.Parse);
            for(int i=0;i<144;i++) wall[i]=i<12 || i>=132 || i%12==0 || i%12==11;
            int count=s[1];
            for(int i=0;i<count;i++) cells[i]=Cell(s[i+2]);
            nw=s.Length-count-2;
            for(int i=0;i<nw;i++) wall[walls[i]=Cell(s[i+count+2])]=true;

            Prepare();
            fixed(int* e=cells) Solve(Cell(s[0]),e,count,depth==2,true);
            Console.WriteLine(bestAction);
        }
    }
}
