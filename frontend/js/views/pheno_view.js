export const phenoView = `
<section class="view" v-if="tab===3">
  <header class="view-head"><h2>性状记载</h2><p class="muted">株高、抽穗、产量、抗性等</p></header>
  <div class="panel" v-if="canDispatch">
    <h3>登记一条</h3>
    <div class="toolbar">
      <select v-model.number="phenoForm.plot_id"><option v-for="p in plots" :key="p.id" :value="p.id">{{ p.plot_code }}</option></select>
      <select v-model="phenoForm.trait_code"><option v-for="t in traits" :key="t.code" :value="t.code">{{ t.name }}</option></select>
      <input v-model.number="phenoForm.value_num" type="number" step="0.1" />
      <button class="btn accent" @click="savePheno">保存</button>
    </div>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>小区</th><th>性状</th><th>值</th><th>观察者</th><th>时刻</th></tr></thead>
    <tbody>
      <tr v-for="r in phenotypes" :key="r.id">
        <td>{{ r.plot_code }}</td><td>{{ r.trait_code }}</td><td class="num">{{ r.value_num }}</td>
        <td>{{ r.observer }}</td><td class="muted">{{ r.observed_at }}</td>
      </tr>
    </tbody>
  </table>
</section>`;
