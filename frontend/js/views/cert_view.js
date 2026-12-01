export const certView = `
<section class="view" v-if="tab===5">
  <header class="view-head"><h2>审定证书</h2><p class="muted">正式证须已封存 DUS；可先落影子草案再升正</p></header>
  <details class="help-block">
    <summary>落库路径说明</summary>
    <p>甲路径把封存校验与正式证插入捆在同一事务，不齐套则正式证表不增行。</p>
    <p>乙路径只写独立影子草案，升正前正式表不动，齐套后由服务端一次迁入正式区。</p>
    <p>未封存 DUS 时页面应读得出「不可正式发证」；有草案双影时要看得出尚未消影。</p>
  </details>
  <div class="panel" v-if="canDispatch">
    <div class="toolbar">
      <select v-model.number="certForm.season_id"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }}</option></select>
      <select v-model.number="certForm.variety_id"><option v-for="v in varieties" :key="v.id" :value="v.id">{{ v.name }}</option></select>
      <input v-model="certForm.conclusion" placeholder="审定结论" style="min-width:180px" />
      <button class="btn" @click="draftCert">写草案</button>
      <button class="btn accent" @click="postFormalCert">正式发证</button>
      <button class="btn" @click="promoteCert">升正草案</button>
    </div>
    <p class="hint">未封存 DUS 时正式发证不得落正式行；草案可先落影子，升正后正式区才增行。</p>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>证号</th><th>季</th><th>品种</th><th>性质</th><th>结论</th><th>开立人</th></tr></thead>
    <tbody>
      <tr v-for="c in certificates" :key="c.id" :class="c.cert_kind">
        <td>{{ c.cert_no || '—' }}</td><td>{{ c.season_code }}</td><td>{{ c.variety_name }}</td>
        <td>
          <span class="pill" :class="c.cert_kind==='formal'?'ok':(c.cert_kind==='voided'?'warn':'warn')">
            {{ c.kind_label || (c.cert_kind==='formal'?'正式证':(c.cert_kind==='draft'?'影子草案':'已作废')) }}
          </span>
        </td>
        <td>{{ c.conclusion }}</td><td class="muted">{{ c.created_by }}</td>
      </tr>
    </tbody>
  </table>
</section>`;
