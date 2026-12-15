// Only the editor borrows a slot in the existing top bar. Keep the real nodes
// (and their listeners), then restore the original header when leaving it.
export function mountEditorHeader(studio, top = document.querySelector('body > .top')) {
  const head=studio.querySelector('.studio-head');
  if(!top || !head)return ()=>{};
  const home=head.ownerDocument.createComment('editor header home');
  head.before(home);
  top.insertBefore(head,top.querySelector('.acct'));
  top.classList.add('editor-top');
  let disposed=false;
  return ()=>{
    if(disposed)return;
    disposed=true;
    if(home.parentNode)home.replaceWith(head);else head.remove();
    top.classList.remove('editor-top');
  };
}
