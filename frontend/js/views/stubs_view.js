export const stubsView = `
<section class="view" v-if="tab===8">
  <header class="view-head"><h2>空桩桥</h2><p class="muted">分子标记实验室 · 田间气象站（501）</p></header>
  <div class="grid-2">
    <div class="panel">
      <h3>分子标记实验室</h3>
      <p class="muted">{{ molabInfo.hint || '加载中…' }}</p>
      <button class="btn" v-if="canDispatch" @click="pingMolab">试跑面板</button>
      <p class="hint" v-if="stubMsg">{{ stubMsg }}</p>
    </div>
    <div class="panel">
      <h3>田间气象站</h3>
      <p class="muted">{{ weatherInfo.hint || '加载中…' }}</p>
      <button class="btn" @click="pingWeather">拉取日值</button>
    </div>
  </div>
</section>`;
