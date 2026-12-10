import React, {useState} from "react";
import {DataComponent, EvidenceChart, DataTable, useDataApp} from "../../data-app-public.jsx";
import "./public.css";

const fields = ["orders","eligible","late","reviewed","low"];
function total(rows) {
  return Object.fromEntries(fields.map(k=>[k,rows.reduce((n,row)=>n+row[k],0)]));
}
function group(rows,key) {
  const groups=new Map();
  for(const row of rows) {
    if(!groups.has(row[key])) groups.set(row[key],[]);
    groups.get(row[key]).push(row);
  }
  return Array.from(groups,([name,items])=>({[key]:name,...total(items)}));
}
export function DashboardContent(){
  const {queries}=useDataApp();
  const rows=queries.cohort.rows;
  const [en,setEn]=useState(false),[month,setMonth]=useState(""),[state,setState]=useState("");
  const t=(zh,eng)=>en?eng:zh;
  const filtered=rows.filter(r=>(!month||r.month===month)&&(!state||r.state===state));
  const totals=total(filtered), fmt=n=>n.toLocaleString(en?"en-US":"zh-CN");
  const rate=(n,d)=>d?(100*n/d).toFixed(2)+"%":"—";
  const metrics=[
    ["orders",t("下单量","Orders"),fmt(totals.orders),t("按下单月份统计","Grouped by purchase month")],
    ["late",t("延迟交付率","Late delivery rate"),rate(totals.late,totals.eligible),t("延迟 / 有效签收","Late / eligible deliveries")+" · "+fmt(totals.late)+" / "+fmt(totals.eligible)],
    ["low",t("低分评价率","Low review rate"),rate(totals.low,totals.reviewed),t("1–2 星 / 已评价","1–2 stars / reviewed")+" · "+fmt(totals.low)+" / "+fmt(totals.reviewed)]
  ];
  const monthly=group(filtered,"month"),ranking=group(filtered,"state").sort((a,b)=>b.late-a.late);
  const labels={state:t("客户州","State"),orders:t("订单","Orders"),eligible:t("有效签收","Eligible deliveries"),late:t("延迟订单","Late orders")};
  function selector(key,label,value,change){
    return <label>{label}<select value={value} onChange={e=>change(e.target.value)}><option value="">{t("全部","All")}</option>{[...new Set(rows.map(r=>r[key]))].sort().map(x=><option key={x}>{x}</option>)}</select></label>;
  }
  return <section className="olist-view">
    <div className="olist-head"><h1>{t("电商履约与评价","Delivery and customer reviews")}</h1><button onClick={()=>setEn(!en)}>{en?"中文":"English"}</button></div>
    <div className="olist-controls">{selector("month",t("下单月份","Purchase month"),month,setMonth)}{selector("state",t("客户所在州","Customer state"),state,setState)}</div>
    <div className="olist-metrics">{metrics.map(([id,title,value,detail])=><DataComponent variant="card" key={id} id={"kpi-"+id} queryId="cohort" title={title} sourceRows={filtered}><strong className="olist-value">{value}</strong><p>{detail}</p></DataComponent>)}</div>
    {filtered.length===0?<p>{t("该筛选组合没有订单。","No orders match these filters.")}</p>:<>
    <EvidenceChart variant="card" id="monthly" queryId="cohort" title={t("每月延迟订单量","Late orders by purchase month")} spec={{type:"bar",x:"month",y:"late",showLegend:false,showXAxisLabel:false,showYAxisLabel:false}} rows={monthly} sourceRows={filtered} height={245}/>
    <DataComponent variant="card" id="states" queryId="cohort" title={t("各州延迟订单负担","Late order burden by state")} sourceRows={filtered} displayRows={ranking}><DataTable rows={ranking} rowKey="state" pageSize={6} columns={Object.entries(labels).map(([field,label])=>({field,label}))}/></DataComponent></>}
    <p>Olist · {t("公开历史数据，按下单月份和州汇总。","Public historical data grouped by purchase month and state.")} <a href="https://github.com/zhangqingyue127/ai-workflow-quality-analytics">{t("完整项目与工作台指南","Full project and workbench guide")}</a></p>
  </section>;
}
