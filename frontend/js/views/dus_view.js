export const dusView = `
<section class="view" v-if="tab===4">
  <header class="view-head"><h2>DUS 审查</h2><p class="muted">特异性 · 一致性 · 稳定性；封存后方可正式发证</p></header>
  <details class="help-block">
    <summary>封存前置说明</summary>
    <p>三柱分数须同时达标，且田间重复小区与核心性状覆盖足够，才允许封存。</p>
    <p>封存后禁止改口；未封存时正式审定证册应保持零增，只能先落影子草案。</p>
    <p>对照品种在位、产量性状可读时，审查页要看得出与对照差是否拉开。</p>
  </details>
  <div class="panel" v-if="canDispatch">
    <h3>提交审查分</h3>
    <div class="toolbar">
      <select v-model.number="dusForm.season_id"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }}</option></select>
      <select v-model.number="dusForm.variety_id"><option v-for="v in varieties" :key="v.id" :value="v.id">{{ v.name }}</option></select>
      <label class="muted">特异性</label>
      <input v-model.number="dusForm.specificity" type="number" step="0.01" min="0" max="1" />
      <label class="muted">一致性</label>
      <input v-model.number="dusForm.uniformity" type="number" step="0.01" min="0" max="1" />
      <label class="muted">稳定性</label>
      <input v-model.number="dusForm.stability" type="number" step="0.01" min="0" max="1" />
      <button class="btn accent" @click="saveDus">保存审查</button>
    </div>
    <p class="hint">审查中可改分；已封存应拒改。封存按钮只对审查中且三柱可读的行亮起。</p>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>季</th><th>品种</th><th>特异</th><th>一致</th><th>稳定</th><th>状态</th><th></th></tr></thead>
    <tbody>
      <tr v-for="d in dusList" :key="d.id">
        <td>{{ d.season_code }}</td><td>{{ d.variety_name }}</td>
        <td class="num">{{ d.specificity }}</td><td class="num">{{ d.uniformity }}</td><td class="num">{{ d.stability }}</td>
        <td>
          <span class="pill" :class="d.status==='sealed'?'ok':(d.status==='rejected'?'bad':'warn')">
            {{ d.status_label || (d.status==='sealed'?'已封存':(d.status==='rejected'?'未通过':'审查中')) }}
          </span>
        </td>
        <td><button class="btn sm" v-if="canDispatch && d.status==='reviewing'" @click="sealDus(d.id)">封存</button></td>
      </tr>
    </tbody>
  </table>
</section>`;
