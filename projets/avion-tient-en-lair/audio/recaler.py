# Cale les phrases de la nouvelle voix sur ses pauses, avec la durée des phrases de l'ancienne voix comme a priori.
import json,re,subprocess,numpy as np
W=json.load(open('mots.json'))
def ph_split(W):
    P=[];cur=[]
    for w in W:
        cur.append(w)
        if re.search(r'[.?!:,…]$',w[0]) or w[0].endswith('...'): P.append(cur);cur=[]
    if cur:P.append(cur)
    return P
P=ph_split(W); old=[(p[0][1],p[-1][2]) for p in P]
x=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','aviontient.mp3','-ac','1','-ar','16000','-f','f32le','-'],capture_output=True).stdout,np.float32)
r=np.sqrt(np.convolve(x*x,np.ones(320)/320,'same')[::160]+1e-12);sp=20*np.log10(r)>-42
runs=[];i=0
while i<len(sp):
    if not sp[i]:
        j=i
        while j<len(sp) and not sp[j]: j+=1
        if (j-i)*.01>=.08: runs.append((i*.01,j*.01))
        i=j
    else:i+=1
st=runs[0][1] if runs and runs[0][0]<.05 else 0;en=[a for a,b in runs if a<len(x)/16000-.3][-1] if runs[-1][1]>len(x)/16000-.05 else len(x)/16000
Q=[(a,b) for a,b in runs if a>st+.05 and b<en]
k=(en-st)/(old[-1][1]-old[0][0])
A=[st]+[b for a,b in Q]+[en];B=[st]+[a for a,b in Q]+[en];L=[0]+[b-a for a,b in Q]+[0]
n=len(P);m=len(Q);INF=1e9;C=np.full((n+1,m+2),INF);K=np.zeros((n+1,m+2),int);C[0,0]=0
oldgap=[0]+[old[i+1][0]-old[i][1] for i in range(n-1)]+[0]
for i in range(1,n+1):
    e=(old[i-1][1]-old[i-1][0])*k
    for j in range(1,m+2):
        for kk in range(max(0,j-8),j):
            if C[i-1,kk]>=INF: continue
            d=B[j]-A[kk]-sum(max(0,min(B[j],q)-max(A[kk],p)) for p,q in Q)
            exp_t=old[i-1][0]*k+st-old[0][0]*k
            c=C[i-1,kk]+4*np.log((d+.2)/(e+.2))**2+.15*abs(A[kk]-exp_t)-(min(L[j],.6)*(.8 if oldgap[i]>.25 else .3) if j<m+1 else 0)
            if c<C[i,j]:C[i,j]=c;K[i,j]=kk
j=m+1;R=[]
for i in range(n,0,-1): kk=K[i,j];R.append((A[kk],B[j]));j=kk
R=R[::-1]
# carte ancien temps -> nouveau temps (points : début et fin de chaque phrase)
pts=[]
for (o0,o1),(n0,n1) in zip(old,R): pts+= [(o0,n0),(o1,n1)]
pts=[(0,0)]+pts+[(old[-1][1]+1.2,R[-1][1]+1.2)]
json.dump({'map':pts,'dur':float(len(x)/16000)},open('carte.json','w'))
for (o0,o1),(n0,n1),p in zip(old,R,P): print(f"{o0:6.2f}->{n0:6.2f} {n1-n0:5.2f}s ({o1-o0:4.2f})  {' '.join(w[0] for w in p)[:50]}")
