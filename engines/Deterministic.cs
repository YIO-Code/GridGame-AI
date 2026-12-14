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
    static Dictionary<ulong,long> memo = new Dictionary<ulong,long>();
    // Each reward contributes to the final score and every subsequent prefix.
    static long[] factor = new long[6];
    static int bestAction, depth;
    static int Cell(int raw) { return raw/10*12+raw%10+13; }
    static double Feature(int offset,int origin,int cell) {
        return weights[offset]+weights[offset+1]*(cell%12-origin%12)+weights[offset+2]*(cell/12-origin/12);
    }
    static unsafe long Solve(int player, int* enemies,int count,int left) {
        ulong key=(ulong)(left*256+player);
        for(int i=0;i<count;i++) key=(key<<8)|(uint)enemies[i];
        long cached;
        if(memo.TryGetValue(key,out cached)) return cached;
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
        long best=long.MinValue;
        int* next=stackalloc int[6];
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
            int n=0;
            for(int i=0;i<count && !dead;i++) {
                if(i==victim) continue;
                double max=double.NegativeInfinity;
                int dest=enemies[i];
                for(int t=0;t<5;t++) {
                    double value=logits[i*5+t]+effects[a*6+labels[t]];
                    if(value<=max) continue;
                    int q=enemies[i]+delta[t];
                    if(wall[q]) continue;
                    bool blocked=false;
                    for(int j=0;j<n;j++) if(next[j]==q) blocked=true;
                    for(int j=i+1;j<count;j++) if(j!=victim && enemies[j]==q) blocked=true;
                    if(!blocked) { max=value; dest=q; }
                }
                next[n++]=dest;
                dead=dest==pos;
            }
            long score=((victim>=0?1:0)-(dead?10:0))*factor[left];
            if(!dead && n>0 && left>1) score+=Solve(pos,next,n,left-1);
            if(score>best) {
                best=score;
                if(left==depth) bestAction=a;
            }
        }
        memo[key]=best;
        return best;
    }
    static unsafe void Main(string[] args) { depth=int.Parse(args[0]);
        using(var f=new BinaryReader(File.OpenRead("coeff.bin")))
            foreach(double[] array in new double[][]{weights,bias,effects})
                for(int i=0;i<array.Length;i++) array[i]=f.ReadDouble();
        long prefix=0, power=1;
        for(int i=1;i<=5;i++) { prefix+=power; factor[i]=(1L<<25)+prefix; power*=32; }
        string line;
        int[] cells=new int[6];
        while((line=Console.ReadLine())!=null) {
            int[] s=Array.ConvertAll(line.Split(' '),int.Parse);
            for(int i=0;i<144;i++) wall[i]=i<12 || i>=132 || i%12==0 || i%12==11;
            int count=s[1];
            for(int i=0;i<count;i++) cells[i]=Cell(s[i+2]);
            nw=s.Length-count-2;
            for(int i=0;i<nw;i++) wall[walls[i]=Cell(s[i+count+2])]=true;
            memo.Clear();
            fixed(int* e=cells) Solve(Cell(s[0]),e,count,depth);
            Console.WriteLine(bestAction);
        }
    }
}
