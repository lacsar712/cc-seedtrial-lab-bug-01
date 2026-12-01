export const plotView = `
<section class="view" v-if="tab===2">
  <header class="view-head"><h2>小区布设</h2><p class="muted">重复区与候选/对照角色</p></header>
  <div class="toolbar">
    <select v-model.number="selectedSeason"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }}</option></select>
    <button class="btn" @click="loadPlots">刷新小区</button>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>小区</th><th>品种</th><th>重复</th><th>角色</th><th>面积㎡</th></tr></thead>
    <tbody>
      <tr v-for="p in plots" :key="p.id">
        <td>{{ p.plot_code }}</td><td>{{ p.variety_name }} <span class="muted">{{ p.variety_code }}</span></td>
        <td class="num">{{ p.replicate_no }}</td><td><span class="pill">{{ p.plot_role }}</span></td>
        <td class="num">{{ p.area_m2 }}</td>
      </tr>
    </tbody>
  </table>
</section>`;
