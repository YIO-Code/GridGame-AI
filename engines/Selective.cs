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
    
    static int penalty=int.Parse(Environment.GetEnvironmentVariable("DEATH_COST"));
    static int Cell(int raw) { return raw/10*12+raw%10+13; }
    static double Feature(int offset,int origin,int cell) {
        return weights[offset]+weights[offset+1]*(cell%12-origin%12)+weights[offset+2]*(cell/12-origin/12);
    }

    static bool Near(int p,int q) {int d=Math.Abs(p-q);return d==1||d==12;}
    static unsafe double Walk(int p,int* e,int n,int i,int* moved,double* probs,int left,double mass,ref double risk) {
        if(left==1){int k=i; while(k<n&&!Near(p,e[k])) k++; if(k==n)return 0;}
        if(i==n) return Second(p,moved,n,mass);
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
                v+=w*Walk(p,e,n,i+1,moved,probs,left,mass*w,ref sub);
                risk+=w*sub;
            }
        }
        return v;
    }

    static bool[] visible=new bool[144*144];
    static bool[] close=new bool[144*144];
    static Dictionary<ulong,double> memo=new Dictionary<ulong,double>();
    static unsafe double Last(int p,int* e,int n){
        int near=0;
        bool hit=false;
        for(int i=0;i<n;i++){
            if(Near(p,e[i])) near++;
            hit|=visible[p*144+e[i]];
        }
        if(near<2)return hit?1:0;
        ulong key=(ulong)p;
        for(int i=0;i<n;i++)key=(key<<8)+(uint)e[i];
        double v;
        if(!memo.TryGetValue(key,out v)){
            v=Solve(p,e,n,1,false);
            if(memo.Count>200000)memo.Clear();
            memo[key]=v;
        }
        return v;
    }
    struct Entry {
        public double w;
        public ulong key;
    }
    static int[] limits={1,10,100,1000,10000};
    static int cap,used;
    static Entry[] heap;
    static double cut;
    static void Push(double w,ulong key){
        if(w<=cut)return;
        int i=1;
        if(used<cap){
            i=++used;
            while(i>1 && heap[i/2].w>w){heap[i]=heap[i/2];i/=2;}
        }else{
            while(i*2<=used){
                int k=i*2;
                if(k<used&&heap[k+1].w<heap[k].w)k++;
                if(heap[k].w>=w)break;
                heap[i]=heap[k];i=k;
            }
        }
        heap[i].w=w;heap[i].key=key;
        if(used==cap)cut=heap[1].w;
    }
    static unsafe double Value(ulong key){
        int* e=stackalloc int[6];int n=0;
        while(key>255){e[n++]=(int)(key&255);key>>=8;}
        for(int i=0;i<n/2;i++){int t=e[i];e[i]=e[n-1-i];e[n-1-i]=t;}
        return Last((int)key,e,n);
    }
    static unsafe void Extend(int p,int* e,int n,int i,int* moved,double* probs,double w,ulong key,double* ub){
        if(w*ub[i]<cut)return;
        int* dest=stackalloc int[5];
        double sum=0;
        for(int t=0;t<5;t++){
            int q=e[i]+delta[t];
            bool ok=!wall[q];
            for(int j=0;j<i && ok;j++)ok=moved[j]!=q;
            for(int j=i+1;j<n && ok;j++)ok=e[j]!=q;
            dest[t]=ok?q:0;
            if(ok)sum+=probs[i*5+t];
        }
        for(int t=0;t<5;t++){
            int q=dest[t];
            if(q==0||q==p)continue;
            double b=w*(probs[i*5+t]/sum);
            if(b<=cut)continue;
            ulong next=(key<<8)|(uint)q;
            if(i+1==n)Push(b,next);
            else{moved[i]=q;Extend(p,e,n,i+1,moved,probs,b,next,ub);}
        }
    }
    static int chosen;
    static double[] table=new double[6*16*144];
    static unsafe double Second(int p,int* e,int n,double mass){
        int near=0,hit=-1,act=-1;
        for(int i=0;i<n;i++){
            if(Near(p,e[i]))near++;
            if(visible[p*144+e[i]]){
                int d=e[i]-p;
                int a=d%12==0?(d<0?1:3):(d<0?5:7);
                if(act<0||a<act||(a==act&&Math.Abs(d)<Math.Abs(e[hit]-p))){act=a;hit=i;}
            }
        }
        double score;
        if(near>=2){
            score=Solve(p,e,n,1,true);
            act=chosen;hit=-1;
            if(act%2==1){
                int d=delta[act/2];
                for(int q=p+d;!wall[q]&&hit<0;q+=d)
                    for(int j=0;j<n;j++)if(e[j]==q)hit=j;
            }
        }else if(near==1){
            score=1;
            for(int i=0;i<n;i++)if(Near(p,e[i])){
                hit=i;
                for(int j=0;j<4;j++)if(e[i]==p+delta[j])act=2*j+1;
            }
        }else if(hit>=0)score=1;
        else{
            score=0;act=1;
            if(!wall[p-12]){
                act=0;
                for(int i=0;i<n;i++)if(Near(p-12,e[i]))act=1;
            }
        }
        if(mass<=cut||n==1&&hit>=0)return score;
        int pos=p+(act%2==0?delta[act/2]:0);
        int* alive=stackalloc int[6];int m=0;
        for(int i=0;i<n;i++){
            if(e[i]==pos)return score;
            if(i!=hit)alive[m++]=e[i];
        }
        double* probs=stackalloc double[30];
        double* ub=stackalloc double[7];ub[m]=1.000000001;
        int k=m;
        for(int i=n-1;i>=0;i--)if(i!=hit){
            k--;
            double max=0,mandatory=0;
            for(int t=0;t<5;t++){
                int q=e[i]+delta[t];
                if(wall[q]){probs[k*5+t]=0;continue;}
                int label=labels[t],offset=label*51;
                double value=bias[label]+Feature(offset+15,e[i],p);
                int slot=0;
                for(int j=0;j<n;j++)if(i!=j){value+=Feature(offset+slot,e[i],e[j]);slot+=3;}
                double w=Math.Exp(value+obstacle[label*144+e[i]])*effects[act*6+label];
                probs[k*5+t]=w;
                if(w>max)max=w;
                bool fixedCell=true;
                for(int j=0;j<k;j++)if(q==alive[j]||Near(q,alive[j]))fixedCell=false;
                for(int j=k+1;j<m;j++)if(q==alive[j])fixedCell=false;
                if(fixedCell)mandatory+=w;
            }
            ub[k]=ub[k+1]*Math.Min(1,max/mandatory);
            if(mass*ub[k]<cut)return score;
        }
        int* moved=stackalloc int[6];
        Extend(pos,alive,m,0,moved,probs,mass,(ulong)pos,ub);
        return score;
    }
    static double[] obstacle=new double[6*144];
    static double[] scores=new double[6],firsts=new double[6];
    static int[] picks=new int[6];
    static void Finish(int a,double now,double score){
        Array.Sort(heap,1,used,Comparer<Entry>.Create((x,y)=>y.w.CompareTo(x.w)));
        double extra=0;int j=0;
        for(int i=0;i<limits.Length;i++){
            while(j<used&&j<limits[i]){
                j++;extra+=heap[j].w*Value(heap[j].key);
            }
            double v=score+extra;
            if(v>scores[i]+1e-12||Math.Abs(v-scores[i])<=1e-12&&now>firsts[i]+1e-12){
                scores[i]=v;firsts[i]=now;picks[i]=a;
            }
        }
    }
    static unsafe double Solve(int player,int* enemies,int count,int left,bool root){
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
                logits[i*5+t]=Math.Exp(value);
            }
        }

        double best = double.NegativeInfinity,early = double.NegativeInfinity;
        int* alive=stackalloc int[6];
        int* moved=stackalloc int[6];
        double* probs=stackalloc double[30];
        for(int ix=0;ix<8;ix++) { int a=root?ix:(ix<4?2*ix+1:2*(ix-4));
            if(left==2){used=0;cut=0;} int d=delta[a/2], pos=player, victim=-1;
            bool dead=false;
            if(a%2==0) {
                pos+=d;
                if(wall[pos]) continue;
                for(int j=0;j<count;j++) if(enemies[j]==pos) dead=true;
            } else {
                for(int q=player+d;!wall[q] && victim<0;q+=d)
                    for(int j=0;j<count;j++) if(enemies[j]==q) victim=j;
            }

            if(!root && best>left-1 && victim<0)continue; int n=0,last=-1,possible=0;
            for(int i=0;i<count;i++) if(i!=victim){
                alive[n]=enemies[i]; if(close[pos*144+alive[n]])possible++;
                if(Near(pos,alive[n])) last=n;
                n++;
            }
            double risk=dead?1:0,tail=0;
            if(!dead && n>0 && (left>1 || last>=0)){
                int j=0;
                for(int i=0;i<count;i++) if(i!=victim){
                    for(int t=0;t<5;t++) probs[j++]=logits[i*5+t]*effects[a*6+labels[t]];
                }
                // Later enemies cannot change immediate risk after the last adjacent one.
                // Keep all occupied cells in the legality checks.
                tail=Walk(pos,alive,n,0,moved,probs,left,1,ref risk);
            }
            if(left==2)Finish(a,(victim>=0?1:0)-penalty*risk,(victim>=0?1:0)-penalty*risk+tail);
            double now=(victim>=0?1:0)-penalty*risk,score=now+tail;
            if(score>best+1e-12 || (Math.Abs(score-best)<=1e-12 && now>early+1e-12)){
                best=score; early=now;
                if(root) chosen=a;
            }
        }
        return best;
    }
    static unsafe void Main(string[] args) { limits=Array.ConvertAll(args,int.Parse);cap=limits[limits.Length-1];heap=new Entry[cap+1];
        using(var f=new BinaryReader(File.OpenRead("coeff.bin")))
            foreach(double[] array in new double[][]{weights,bias,effects})
                for(int i=0;i<array.Length;i++) array[i]=f.ReadDouble();
        for(int i=0;i<48;i++)effects[i]=Math.Exp(effects[i]); string line;
        int[] cells=new int[6];
        while((line=Console.ReadLine())!=null) {
            int[] s=Array.ConvertAll(line.Split(' '),int.Parse);
            for(int i=0;i<144;i++) wall[i]=i<12 || i>=132 || i%12==0 || i%12==11;
            int count=s[1];
            for(int i=0;i<count;i++) cells[i]=Cell(s[i+2]);
            nw=s.Length-count-2;
            for(int i=0;i<nw;i++) wall[walls[i]=Cell(s[i+count+2])]=true;

            memo.Clear();
            Array.Clear(visible,0,visible.Length);
            for(int x=13;x<=130;x++)if(!wall[x]){
                for(int t=0;t<4;t++)for(int y=x+delta[t];!wall[y];y+=delta[t])visible[x*144+y]=true;
                for(int y=13;y<=130;y++)close[x*144+y]=Math.Abs(x/12-y/12)+Math.Abs(x%12-y%12)<=2;
            }
            for(int i=0;i<limits.Length;i++)scores[i] = double.NegativeInfinity;
            for(int l=0;l<6;l++)for(int x=13;x<=130;x++){
                double v=0;for(int j=0;j<nw;j++)v+=Feature(l*51+18+3*j,x,walls[j]);
                obstacle[l*144+x]=v;
            }
            fixed(int* e=cells) Solve(Cell(s[0]),e,count,2,true);
            Console.WriteLine(string.Join(" ",picks));
        }
    }
}
