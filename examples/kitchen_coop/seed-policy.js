// Independently written public-state salad baseline. No other seat's code or memory.
let level = null, board = null, staging = null;
export function act(o) {
  const rows=o.level.rows, W=o.level.width,H=o.level.height;
  const floor=(x,y)=>x>=0&&y>=0&&x<W&&y<H&&(rows[y][x]==='.'||rows[y][x]==='='&&o.level.hatch.state==='open');
  const me=o.me, byTile=new Map(o.items.filter(i=>i.loc.tile&&!i.loc.stack).map(i=>[i.loc.tile.join(','),i]));
  const held=o.items.find(i=>i.id===me.held);
  const stations=c=>rows.flatMap((r,y)=>[...r].flatMap((v,x)=>c.includes(v)?[[x,y]]:[]));
  const dist=(a,b)=>Math.hypot(a[0]-b[0],a[1]-b[1]);
  const start=[Math.floor(me.x),Math.floor(me.y)], q=[start], paths=new Map([[start.join(','),[]]]);
  for(let n=0;n<q.length;n++)for(const [dx,dy]of [[1,0],[-1,0],[0,1],[0,-1]]){
    const p=[q[n][0]+dx,q[n][1]+dy], k=p.join(',');
    if(floor(...p)&&!paths.has(k)){paths.set(k,[...paths.get(q[n].join(',')),p]);q.push(p);}
  }
  const approaches=t=>[[t[0]+1,t[1]],[t[0]-1,t[1]],[t[0],t[1]+1],[t[0],t[1]-1]].filter(p=>paths.has(p.join(',')));
  const cost=t=>Math.min(...approaches(t).map(p=>paths.get(p.join(',')).length));
  const nearest=ts=>ts.filter(t=>Number.isFinite(cost(t))).sort((a,b)=>cost(a)-cost(b)||a[0]-b[0]||a[1]-b[1])[0];
  const command=(verb,t)=>{
    if(!t)return {action:{}};
    const d=Math.hypot(me.x-Math.max(t[0],Math.min(me.x,t[0]+1)),me.y-Math.max(t[1],Math.min(me.y,t[1]+1)));
    if(d<=.64)return {action:{act:verb,target:t}};
    const app=approaches(t).sort((a,b)=>paths.get(a.join(',')).length-paths.get(b.join(',')).length)[0];
    if(!app)return {action:{}};
    const path=paths.get(app.join(',')),p=path[0]||app, dx=p[0]+.5-me.x,dy=p[1]+.5-me.y;
    const other=o.chefs.find(c=>c.seat!==o.seat&&Math.hypot(c.x-p[0]-.5,c.y-p[1]-.5)<.5);
    if(other&&o.tick%20<8)return {action:{move:[0,.4]}};
    return {action:{move:[Math.max(-1,Math.min(1,dx*3)),Math.max(-1,Math.min(1,dy*3))]}};
  };
  if(level!==o.level.id){
    level=o.level.id;
    const boards=stations('B').filter(t=>Number.isFinite(cost(t))).sort((a,b)=>a[1]-b[1]||a[0]-b[0]);
    board=nearest(boards);
    const counters=stations('C').filter(t=>Number.isFinite(cost(t))).sort((a,b)=>dist(a,board||start)-dist(b,board||start)||a[0]-b[0]||a[1]-b[1]);
    staging=counters[0];
  }
  const plate=staging&&byTile.get(staging.join(','));
  if(held?.kind==='extinguisher')return command('grab',nearest(stations('C').filter(t=>!byTile.has(t.join(',')))));
  if(held?.kind==='plate'&&!held.clean)return command('grab',nearest(stations('W')));
  if(held?.kind==='plate'){
    if(held.contents.includes('tomato:chopped')&&held.contents.includes('cabbage:chopped'))return command('grab',nearest(stations('P')));
    return command('grab',staging);
  }
  if(held?.kind==='ingredient'){
    if(held.state==='chopped'&&plate?.kind==='plate')return command('grab',staging);
    if(held.state==='raw')return command('grab',board);
    return command('grab',nearest(stations('X')));
  }
  if(!plate){
    const rack=nearest(stations('Y').filter(t=>o.stacks['rack@'+t.join(',')]>0));
    if(rack)return command('grab',rack);
    const dirty=nearest(stations('U').filter(t=>o.stacks['return@'+t.join(',')]>0));
    if(dirty)return command('grab',dirty);
    const sink=nearest(stations('W').filter(t=>o.stacks['sink@'+t.join(',')]?.length));
    return command('use',sink);
  }
  if(plate.kind!=='plate')return command('grab',staging);
  if(plate.contents.length===2)return command('grab',staging);
  const ingredient=board&&byTile.get(board.join(','));
  if(ingredient)return command(ingredient.state==='raw'?'use':'grab',board);
  return command('grab',nearest(stations(plate.contents.includes('cabbage:chopped')?'T':'L')));
}
