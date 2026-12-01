export const seasonView = `
<section class="view" v-if="tab===1">
  <header class="view-head"><h2>试验季</h2><p class="muted">开季、入试与关季；关季后性状记载应停写</p></header>
  <details class="help-block">
    <summary>试验季口径</summary>
    <p>开放态才允许入试与布设小区；关季后应禁止再记性状。</p>
    <p>品种作物须与试验季作物一致，否则不得入试。</p>
    <p>入试与小区计数要和田间本册、总览同源，避免只改页色。</p>
  </details>
  <div class="panel" v-if="canDispatch">
    <h3>新开试验季</h3>
    <div class="toolbar">
      <input v-model="seasonForm.code" placeholder="编号 SQ-…" />
      <input v-model="seasonForm.crop" placeholder="作物" />
      <input v-model="seasonForm.region" placeholder="区域" />
      <input v-model.number="seasonForm.year" type="number" />
      <button class="btn accent" @click="createSeason">创建</button>
    </div>
    <p class="hint">创建后默认开放入试；关季会锁住后续性状记载写口。</p>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>编号</th><th>作物</th><th>区域</th><th>年</th><th>状态</th><th>入试</th><th>小区</th><th></th></tr></thead>
    <tbody>
      <tr v-for="s in seasons" :key="s.id">
        <td>{{ s.code }}</td><td>{{ s.crop }}</td><td>{{ s.region }}</td><td>{{ s.year }}</td>
        <td>
          <span class="pill" :class="s.status==='open'?'ok':'warn'">
            {{ s.status==='open'?'开放入试':'已关季' }}
          </span>
        </td>
        <td class="num">{{ s.entry_count }}</td><td class="num">{{ s.plot_count }}</td>
        <td><button class="btn sm" v-if="canDispatch && s.status==='open'" @click="closeSeason(s.id)">关季</button></td>
      </tr>
    </tbody>
  </table>
</section>`;
