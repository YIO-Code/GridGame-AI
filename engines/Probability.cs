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
        double* logits=stackalloc double[30];
        for(int i=0;i<count;i++) {
            for(int t=0;t<5;t++) {
                int label=labels[t], offset=label*51, origin=enemies[i];
                double value=bias[label]+Feature(offset+15,origin,player);
                int slot=0;
                for(int j=0;j<count;j++) if(j!=i) {
                    value+=Feature(offset+slot,origin,enemies[j]);
                    slot+=3;
                }
                for(int j=0;j<nw;j++) value+=Feature(offset+18+3*j,origin,walls[j]);
                logits[i*5+t]=value;
            }
        }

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
                    for(int t=0;t<5;t++) probs[j++]=Math.Exp(logits[i*5+t]+effects[a*6+labels[t]]);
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
    static unsafe void Main(string[] args) { depth=int.Parse(args[0]);
        using(var f=new BinaryReader(File.OpenRead("coeff.bin")))
            foreach(double[] array in new double[][]{weights,bias,effects})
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

            fixed(int* e=cells) Solve(Cell(s[0]),e,count,depth==2,true);
            Console.WriteLine(bestAction);
        }
    }
}
