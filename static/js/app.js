function openModal(id){document.getElementById(id).classList.add('show')}
function closeModal(id){document.getElementById(id).classList.remove('show')}
async function saveStudent(e){e.preventDefault();const payload={roll_no:roll.value,name:name.value,department:dept.value,email:email.value};const r=await fetch('/api/students',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});const d=await r.json();if(d.ok)location.reload();else alert(d.error||'Unable to save student.')}
async function removeStudent(id){if(!confirm('Delete this student and related attendance?'))return;const r=await fetch(`/api/students/${id}/delete`,{method:'POST'});if((await r.json()).ok)location.reload()}
async function saveSession(e){e.preventDefault();const r=await fetch('/api/sessions',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({title:sessionTitle.value,subject:sessionSubject.value})});const d=await r.json();if(d.ok)location.reload();else alert(d.error)}
async function endSession(id){if(!confirm('Close this session?'))return;const r=await fetch(`/api/sessions/${id}/close`,{method:'POST'});if((await r.json()).ok)location.reload()}
