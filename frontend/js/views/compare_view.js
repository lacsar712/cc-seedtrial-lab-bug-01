export const compareView = `
<section class="view" v-if="tab===9">
  <header class="view-head"><h2>对照差异</h2><p class="muted">候选相对对照的性状均值差 · 矩阵总览</p></header>
  <div class="toolbar">
    <select v-model.number="selectedSeason"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }}</option></select>
    <select v-model.number="compareVarietyId"><option v-for="v in varieties" :key="v.id" :value="v.id">{{ v.name }}</option></select>
    <button class="btn accent" @click="loadCompare">算差异</button>
    <button class="btn" @click="loadMatrix">季矩阵</button>
  </div>
  <div class="panel" v-if="compareResult">
    <h3>{{ compareResult.candidate && compareResult.candidate.name }} vs {{ compareResult.check && compareResult.check.name }}</h3>
    <table class="data-table stripe">
      <thead><tr><th>性状</th><th>候选均值</th><th>对照均值</th><th>差</th><th>候选跨度</th></tr></thead>
      <tbody>
        <tr v-for="it in compareResult.items" :key="it.trait_code">
          <td>{{ it.trait_code }}</td>
          <td class="num">{{ it.candidate.mean }}</td>
          <td class="num">{{ it.check.mean }}</td>
          <td class="num">{{ it.delta_mean }}</td>
          <td class="num">{{ it.candidate.span }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="panel" v-if="matrixRows.length">
    <h3>入试矩阵</h3>
    <table class="data-table">
      <thead><tr><th>品种</th><th>角色</th><th>均值摘要</th></tr></thead>
      <tbody>
        <tr v-for="r in matrixRows" :key="r.variety_id">
          <td>{{ r.variety_name }} <span class="muted">{{ r.variety_code }}</span></td>
          <td><span class="pill">{{ r.entry_role }}</span></td>
          <td class="muted">{{ formatMeans(r.means) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
  <div class="panel" v-if="coverageRows.length">
    <h3>性状覆盖</h3>
    <table class="data-table">
      <thead><tr><th>品种</th><th>已覆盖</th><th>缺失</th><th>齐套</th></tr></thead>
      <tbody>
        <tr v-for="c in coverageRows" :key="c.variety_code">
          <td>{{ c.variety_name }}</td>
          <td>{{ c.covered.join(', ') }}</td>
          <td class="muted">{{ c.missing.join(', ') || '—' }}</td>
          <td><span class="pill" :class="c.complete?'ok':'bad'">{{ c.complete ? '齐' : '缺' }}</span></td>
        </tr>
      </tbody>
    </table>
  </div>
</section>`;
