/** Department points leaderboard rendered from the current-month admin route. */
import { getAdminCourses, getAdminPoints } from "../api/admin-api.js";
import { createDataTable } from "../components/data-table.js";
import { createEmptyState } from "../components/empty-state.js";
import { createErrorState } from "../components/error-state.js";
import { createLeaderboard } from "../components/leaderboard.js";
import { createSkeleton } from "../components/skeleton.js";
import { createFormField } from "../components/form-field.js";
import { initAdminPage, setPageTitle } from "../core/layout.js";
const root=document.getElementById("page-content");
let courses=[];
let courseFilter="";
let levelFilter="";
let rows=[];
/** Mounts the department points page. */
async function start(){initAdminPage("points");if(!root||!document.querySelector(".app-shell"))return;setPageTitle("Points Leaderboard");root.append(createSkeleton({lines:6}));await load();}
/** Loads the current month ranking available from the API. */
async function load(){try{[courses,rows]=await Promise.all([getAdminCourses(),getAdminPoints(courseFilter,levelFilter)]);render();}catch(e){root.replaceChildren(createErrorState(e.message||"Points could not be loaded.",load));}}
/** Renders top-three medals and the full current-month table. */
function render(){
  root.replaceChildren();
  const p=document.createElement("section"); p.className="page-stack";
  const h=document.createElement("h2"); h.textContent="Points this month";
  const filters=document.createElement("div"); filters.className="todo-form-grid";
  const course=createFormField({label:"Course",name:"course",options:[{value:"",text:"All courses"},...courses.map(c=>({value:c.id,text:`${c.code} - ${c.title}`}))]});
  const courseSelect=course.querySelector("select"); courseSelect.value=courseFilter;
  courseSelect.addEventListener("change",async()=>{courseFilter=courseSelect.value;await load();});
  const level=createFormField({label:"Level",name:"level",options:[{value:"",text:"All levels"},...["1","2","3","4","5"].map(value=>({value,text:`Level ${value}`}))]});
  const levelSelect=level.querySelector("select"); levelSelect.value=levelFilter;
  levelSelect.addEventListener("change",async()=>{levelFilter=levelSelect.value;await load();});
  filters.append(course,level);
  const top=document.createElement("section"); top.className="card dashboard-section";
  const th=document.createElement("h2"); th.textContent="Top 3";
  top.append(th,createLeaderboard(rows.slice(0,3).map(r=>({name:r.full_name,points:r.points,rank:r.rank})),"No points this month."));
  p.append(h,filters,top,rows.length?createDataTable({label:"Department points ranking",emptyMessage:"No points this month.",rows,columns:[
    {key:"rank",label:"Rank"},
    {key:"full_name",label:"Student"},
    {key:"level",label:"Level",render:r=>r.level||"-"},
    {key:"points",label:"Points",render:r=>Object.assign(document.createElement("span"),{className:"tabular-nums",textContent:String(r.points)})},
  ]}):createEmptyState("No points this month."));
  root.append(p);
}
start();
