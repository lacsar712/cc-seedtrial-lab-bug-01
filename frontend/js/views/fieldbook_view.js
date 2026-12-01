export const fieldbookView = `
<section class="view" v-if="tab===10">
  <header class="view-head">
    <h2>田间本册</h2>
    <p class="muted">入试、小区重复、性状齐套、DUS 封存与正式证对照，一眼看出能不能发证</p>
  </header>
  <div class="panel">
    <div class="toolbar">
      <select v-model.number="selectedSeason">
        <option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }} · {{ s.crop }}</option>
      </select>
      <button class="btn" @click="loadFieldbook">刷新本册</button>
      <button class="btn" @click="loadReadyQueue">可发证队列</button>
    </div>
    <p class="hint" v-if="fieldbook && fieldbook.hints">{{ (fieldbook.hints || []).join('；') }}</p>
  </div>
  <div class="cards" v-if="fieldbook && fieldbook.summary">
    <div class="card"><div class="k">入试品种</div><div class="v">{{ fieldbook.summary.varieties }}</div></div>
    <div class="card"><div class="k">DUS已封</div><div class="v">{{ fieldbook.summary.dus_sealed }}</div></div>
    <div class="card"><div class="k">正式证</div><div class="v">{{ fieldbook.summary.formal_certs }}</div></div>
    <div class="card"><div class="k">草案证</div><div class="v">{{ fieldbook.summary.draft_certs }}</div></div>
  </div>
  <table class="data-table stripe" v-if="fieldbook">
    <thead>
      <tr>
        <th>角色</th><th>品种</th><th>重复</th><th>性状</th><th>缺性状</th>
        <th>DUS</th><th>产量档</th><th>正式/草案</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="r in fieldbook.rows" :key="r.entry_id">
        <td>{{ r.entry_role }}</td>
        <td>{{ r.variety_name }} <span class="muted">{{ r.variety_code }}</span></td>
        <td>
          <span class="pill" :class="r.replicate_ok ? 'ok' : 'warn'">
            {{ r.replicate_groups }} 组 / {{ r.plot_count }} 小区
          </span>
        </td>
        <td>{{ r.phenotype_rows }} 行 · {{ r.trait_kinds }} 种</td>
        <td class="muted">{{ (r.missing_traits || []).join('、') || '齐全' }}</td>
        <td>
          <span class="pill" :class="(r.dus && r.dus.status==='sealed') ? 'ok' : 'warn'">
            {{ (r.dus && r.dus.status) || '无审查' }}
          </span>
        </td>
        <td>{{ r.yield_band }} <span class="muted" v-if="r.yield_mean!=null">均 {{ r.yield_mean }}</span></td>
        <td>{{ (r.certs && r.certs.formal) || 0 }} / {{ (r.certs && r.certs.draft) || 0 }}</td>
      </tr>
    </tbody>
  </table>
  <div class="panel" v-if="readyQueue && readyQueue.length">
    <h3>可发证队列</h3>
    <p class="muted">已封存 DUS 且尚无正式证的候选，可走正式落库或影子升正</p>
    <ul class="plain-list">
      <li v-for="q in readyQueue" :key="q.season_id + '-' + q.variety_id">
        {{ q.season_code }} · {{ q.variety_name }}（{{ q.variety_code }}）
        <span class="muted" v-if="q.has_draft">有草案待升正</span>
        <span class="pill warn" v-if="!q.replicate_ok">重复不足</span>
      </li>
    </ul>
  </div>
</section>`;
