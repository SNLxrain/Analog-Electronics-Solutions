// 动态 SVG 模拟电子技术电路原理图渲染器（零外部依赖，覆盖全部 16 类电路模板）
window.SchematicRenderer = (function () {
  function esc(v) {
    return String(v === undefined || v === null ? "" : v)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  function p(question, key, fallback) {
    if (question && question.params_display && question.params_display[key]) {
      return esc(question.params_display[key]);
    }
    return fallback || key;
  }

  function wrapSvg(inner, caption) {
    return `
      <svg viewBox="0 0 360 220" xmlns="http://www.w3.org/2000/svg" stroke="#1e293b" stroke-width="1.8" fill="none" font-family="Consolas, 'Microsoft YaHei', sans-serif" font-size="11">
        ${inner}
      </svg>
      <div style="font-size:11.5px;color:#64748b;margin-top:4px;text-align:center;">${esc(caption)}</div>
    `;
  }

  function render(question) {
    const st = (question && question.schematic_type) || "";

    // 1. 分压式共射（直流偏置 / 旁路C_E小信号 / 无旁路带载小信号）
    if (st === "ce_divider_bias" || st === "ce_bypassed_ac" || st === "ce_unbypassed_ac") {
      const hasCe = st === "ce_bypassed_ac";
      const hasRL = st === "ce_unbypassed_ac";
      return wrapSvg(`
        <!-- Vcc Rail -->
        <line x1="90" y1="22" x2="260" y2="22" stroke="#dc2626"/>
        <text x="160" y="15" fill="#dc2626" stroke="none" font-weight="bold">+Vcc ${p(question, "Vcc", "")}</text>
        <!-- Rb1 -->
        <line x1="115" y1="22" x2="115" y2="42"/>
        <rect x="107" y="42" width="16" height="34" fill="#f8fafc"/>
        <text x="54" y="62" fill="#0f172a" stroke="none">Rb1 ${p(question, "Rb1", "")}</text>
        <line x1="115" y1="76" x2="115" y2="110"/>
        <!-- Rb2 -->
        <line x1="115" y1="110" x2="115" y2="132"/>
        <rect x="107" y="132" width="16" height="34" fill="#f8fafc"/>
        <text x="54" y="152" fill="#0f172a" stroke="none">Rb2 ${p(question, "Rb2", "")}</text>
        <line x1="115" y1="166" x2="115" y2="195"/>
        <!-- Input coupling -->
        <line x1="35" y1="110" x2="68" y2="110"/>
        <line x1="68" y1="101" x2="68" y2="119"/>
        <line x1="74" y1="101" x2="74" y2="119"/>
        <line x1="74" y1="110" x2="175" y2="110"/>
        <text x="20" y="104" fill="#1a56db" stroke="none">vi</text>
        <!-- Rc -->
        <line x1="205" y1="22" x2="205" y2="42"/>
        <rect x="197" y="42" width="16" height="34" fill="#f8fafc"/>
        <text x="218" y="60" fill="#0f172a" stroke="none">Rc ${p(question, "Rc", "")}</text>
        <line x1="205" y1="76" x2="205" y2="92"/>
        <!-- NPN BJT -->
        <circle cx="193" cy="110" r="21" stroke="#334155" stroke-width="1.4"/>
        <line x1="178" y1="97" x2="178" y2="123" stroke-width="2.4"/>
        <line x1="178" y1="104" x2="205" y2="92"/>
        <line x1="178" y1="116" x2="205" y2="128"/>
        <polygon points="205,128 197,127 201,121" fill="#1e293b"/>
        <text x="155" y="92" fill="#1a56db" stroke="none">β=${p(question, "beta", "100")}</text>
        <!-- Re -->
        <line x1="205" y1="128" x2="205" y2="142"/>
        <rect x="197" y="142" width="16" height="32" fill="#f8fafc"/>
        <text x="148" y="164" fill="#0f172a" stroke="none">Re ${p(question, "Re", "")}</text>
        <line x1="205" y1="174" x2="205" y2="195"/>
        ${hasCe ? `
          <line x1="205" y1="135" x2="252" y2="135"/>
          <line x1="252" y1="135" x2="252" y2="154"/>
          <line x1="243" y1="154" x2="261" y2="154"/>
          <line x1="243" y1="160" x2="261" y2="160"/>
          <line x1="252" y1="160" x2="252" y2="195"/>
          <text x="265" y="162" fill="#0e9f6e" stroke="none" font-weight="bold">Ce(旁路)</text>
        ` : ""}
        <!-- Output -->
        <line x1="205" y1="84" x2="265" y2="84"/>
        <line x1="265" y1="76" x2="265" y2="92"/>
        <line x1="271" y1="76" x2="271" y2="92"/>
        <line x1="271" y1="84" x2="320" y2="84"/>
        <text x="323" y="88" fill="#1a56db" stroke="none">vo</text>
        ${hasRL ? `
          <line x1="302" y1="84" x2="302" y2="122"/>
          <rect x="294" y="122" width="16" height="34" fill="#f8fafc"/>
          <line x1="302" y1="156" x2="302" y2="195"/>
          <text x="314" y="143" fill="#0f172a" stroke="none">RL ${p(question, "RL", "")}</text>
        ` : ""}
        <!-- Ground -->
        <line x1="90" y1="195" x2="315" y2="195"/>
        <line x1="192" y1="201" x2="218" y2="201"/>
        <line x1="199" y1="207" x2="211" y2="207"/>
      `, hasCe ? "分压式共射电路（含射极旁路电容 Ce）" : (hasRL ? "无旁路电容带载共射电路" : "分压式射极偏置共射放大电路"));
    }

    // 2. 固定偏置共射
    if (st === "ce_fixed_bias") {
      return wrapSvg(`
        <line x1="100" y1="24" x2="250" y2="24" stroke="#dc2626"/>
        <text x="148" y="16" fill="#dc2626" stroke="none" font-weight="bold">+Vcc=${p(question, "Vcc")}</text>
        <line x1="125" y1="24" x2="125" y2="52"/>
        <rect x="117" y="52" width="16" height="40" fill="#f8fafc"/>
        <text x="48" y="76" fill="#0f172a" stroke="none">Rb=${p(question, "Rb")}</text>
        <line x1="125" y1="92" x2="125" y2="125"/>
        <line x1="125" y1="125" x2="178" y2="125"/>
        <line x1="205" y1="24" x2="205" y2="52"/>
        <rect x="197" y="52" width="16" height="38" fill="#f8fafc"/>
        <text x="220" y="74" fill="#0f172a" stroke="none">Rc=${p(question, "Rc")}</text>
        <line x1="205" y1="90" x2="205" y2="108"/>
        <circle cx="193" cy="125" r="21" stroke="#334155" stroke-width="1.4"/>
        <line x1="178" y1="112" x2="178" y2="138" stroke-width="2.4"/>
        <line x1="178" y1="119" x2="205" y2="108"/>
        <line x1="178" y1="131" x2="205" y2="143"/>
        <polygon points="205,143 197,142 201,136" fill="#1e293b"/>
        <line x1="205" y1="143" x2="205" y2="192"/>
        <line x1="185" y1="192" x2="225" y2="192"/>
        <line x1="193" y1="198" x2="217" y2="198"/>
        <text x="224" y="130" fill="#1a56db" stroke="none">β=${p(question, "beta")}</text>
      `, "固定偏置共射极放大电路");
    }

    // 3. 共集电极（射极跟随器）
    if (st === "cc_follower") {
      return wrapSvg(`
        <line x1="110" y1="22" x2="245" y2="22" stroke="#dc2626"/>
        <text x="160" y="15" fill="#dc2626" stroke="none" font-weight="bold">+Vcc</text>
        <line x1="130" y1="22" x2="130" y2="48"/>
        <rect x="122" y="48" width="16" height="34" fill="#f8fafc"/>
        <text x="62" y="68" fill="#0f172a" stroke="none">Rb ${p(question, "Rb")}</text>
        <line x1="130" y1="82" x2="130" y2="106"/>
        <rect x="44" y="99" width="28" height="14" fill="#f8fafc"/>
        <text x="40" y="93" fill="#0f172a" stroke="none">Rs ${p(question, "Rs")}</text>
        <line x1="25" y1="106" x2="44" y2="106"/>
        <line x1="72" y1="106" x2="178" y2="106"/>
        <line x1="205" y1="22" x2="205" y2="88"/>
        <circle cx="193" cy="106" r="21" stroke="#334155" stroke-width="1.4"/>
        <line x1="178" y1="93" x2="178" y2="119" stroke-width="2.4"/>
        <line x1="178" y1="100" x2="205" y2="88"/>
        <line x1="178" y1="112" x2="205" y2="124"/>
        <polygon points="205,124 197,123 201,117" fill="#1e293b"/>
        <line x1="205" y1="124" x2="205" y2="145"/>
        <rect x="197" y="145" width="16" height="32" fill="#f8fafc"/>
        <text x="142" y="165" fill="#0f172a" stroke="none">Re ${p(question, "Re")}</text>
        <line x1="205" y1="177" x2="205" y2="196"/>
        <!-- Emitter Output & RL -->
        <line x1="205" y1="134" x2="285" y2="134"/>
        <rect x="277" y="145" width="16" height="32" fill="#f8fafc"/>
        <line x1="285" y1="134" x2="285" y2="145"/>
        <line x1="285" y1="177" x2="285" y2="196"/>
        <text x="297" y="165" fill="#0f172a" stroke="none">RL ${p(question, "RL")}</text>
        <text x="295" y="130" fill="#1a56db" stroke="none" font-weight="bold">vo(射极输出)</text>
        <line x1="170" y1="196" x2="305" y2="196"/>
      `, "共集电极放大电路（射极跟随器）");
    }

    // 4. MOSFET 分压共源放大电路
    if (st === "mosfet_cs") {
      return wrapSvg(`
        <line x1="90" y1="22" x2="260" y2="22" stroke="#dc2626"/>
        <text x="150" y="15" fill="#dc2626" stroke="none" font-weight="bold">+Vdd=${p(question, "Vdd")}</text>
        <line x1="115" y1="22" x2="115" y2="45"/><rect x="107" y="45" width="16" height="32" fill="#f8fafc"/>
        <text x="48" y="65" fill="#0f172a" stroke="none">Rg1 ${p(question, "Rg1")}</text>
        <line x1="115" y1="77" x2="115" y2="135"/><rect x="107" y="135" width="16" height="32" fill="#f8fafc"/>
        <text x="48" y="155" fill="#0f172a" stroke="none">Rg2 ${p(question, "Rg2")}</text>
        <line x1="115" y1="167" x2="115" y2="195"/>
        <line x1="115" y1="112" x2="174" y2="112"/>
        <!-- Rd -->
        <line x1="205" y1="22" x2="205" y2="45"/><rect x="197" y="45" width="16" height="32" fill="#f8fafc"/>
        <text x="218" y="65" fill="#0f172a" stroke="none">Rd ${p(question, "Rd")}</text>
        <line x1="205" y1="77" x2="205" y2="96"/>
        <!-- NMOS symbol -->
        <line x1="174" y1="96" x2="174" y2="128" stroke-width="2"/>
        <line x1="181" y1="94" x2="181" y2="130" stroke-width="2.4"/>
        <line x1="181" y1="98" x2="205" y2="98"/>
        <line x1="181" y1="126" x2="205" y2="126"/>
        <line x1="205" y1="126" x2="205" y2="195"/>
        <!-- Output RL -->
        <line x1="205" y1="88" x2="290" y2="88"/>
        <line x1="290" y1="88" x2="290" y2="125"/><rect x="282" y="125" width="16" height="34" fill="#f8fafc"/>
        <line x1="290" y1="159" x2="290" y2="195"/>
        <text x="302" y="146" fill="#0f172a" stroke="none">RL ${p(question, "RL")}</text>
        <line x1="95" y1="195" x2="310" y2="195"/>
      `, "N沟道增强型 MOSFET 分压偏置共源放大电路");
    }

    // 5. 长尾差分放大电路
    if (st === "diff_amp") {
      return wrapSvg(`
        <line x1="100" y1="20" x2="260" y2="20" stroke="#dc2626"/>
        <text x="155" y="14" fill="#dc2626" stroke="none" font-weight="bold">+Vcc=${p(question, "Vcc")}</text>
        <line x1="135" y1="20" x2="135" y2="40"/><rect x="128" y="40" width="14" height="28" fill="#f8fafc"/>
        <line x1="135" y1="68" x2="135" y2="86"/>
        <line x1="225" y1="20" x2="225" y2="40"/><rect x="218" y="40" width="14" height="28" fill="#f8fafc"/>
        <line x1="225" y1="68" x2="225" y2="86"/>
        <text x="80" y="58" fill="#0f172a" stroke="none">Rc ${p(question, "Rc")}</text>
        <!-- T1 & T2 -->
        <line x1="116" y1="86" x2="116" y2="112" stroke-width="2.2"/>
        <line x1="116" y1="92" x2="135" y2="86"/><line x1="116" y1="106" x2="135" y2="116"/>
        <line x1="244" y1="86" x2="244" y2="112" stroke-width="2.2"/>
        <line x1="244" y1="92" x2="225" y2="86"/><line x1="244" y1="106" x2="225" y2="116"/>
        <line x1="65" y1="99" x2="116" y2="99"/><text x="35" y="103" fill="#1a56db" stroke="none">vi1</text>
        <line x1="244" y1="99" x2="295" y2="99"/><text x="302" y="103" fill="#1a56db" stroke="none">vi2</text>
        <!-- Output at T1 collector -->
        <line x1="135" y1="77" x2="180" y2="77"/><text x="150" y="72" fill="#0e9f6e" stroke="none" font-weight="bold">vo1(单端)</text>
        <!-- Tail Ree -->
        <line x1="135" y1="116" x2="135" y2="130"/><line x1="225" y1="116" x2="225" y2="130"/>
        <line x1="135" y1="130" x2="225" y2="130"/>
        <line x1="180" y1="130" x2="180" y2="145"/><rect x="172" y="145" width="16" height="32" fill="#f8fafc"/>
        <text x="194" y="165" fill="#0f172a" stroke="none">Ree ${p(question, "Ree")}</text>
        <line x1="180" y1="177" x2="180" y2="196"/>
        <text x="150" y="212" fill="#1a56db" stroke="none" font-weight="bold">-Vee=-${p(question, "Vee")}</text>
      `, "长尾式对称差分放大电路（双端输入、单端输出）");
    }

    // 6. 集成运放系列（两级级联 / 反相求和 / 差分减法）
    if (st === "opamp_two_stage" || st === "opamp_summing" || st === "opamp_subtractor") {
      if (st === "opamp_two_stage") {
        return wrapSvg(`
          <!-- Stage 1 OpAmp -->
          <polygon points="105,85 105,145 160,115" fill="#f8fafc"/>
          <text x="110" y="104" fill="#dc2626" stroke="none" font-weight="bold">-</text>
          <text x="110" y="132" fill="#0e9f6e" stroke="none" font-weight="bold">+</text>
          <line x1="25" y1="98" x2="52" y2="98"/><rect x="52" y="91" width="30" height="14" fill="#f8fafc"/>
          <line x1="82" y1="98" x2="105" y2="98"/>
          <text x="12" y="94" fill="#1a56db" stroke="none">vi</text>
          <text x="48" y="85" fill="#0f172a" stroke="none">R1=${p(question, "R1")}</text>
          <!-- Rf1 -->
          <line x1="94" y1="98" x2="94" y2="55"/><line x1="94" y1="55" x2="114" y2="55"/>
          <rect x="114" y="48" width="34" height="14" fill="#f8fafc"/>
          <line x1="148" y1="55" x2="172" y2="55"/><line x1="172" y1="55" x2="172" y2="115"/>
          <text x="102" y="42" fill="#0f172a" stroke="none">Rf1=${p(question, "Rf1")}</text>
          <line x1="105" y1="128" x2="92" y2="128"/><line x1="92" y1="128" x2="92" y2="158"/><line x1="84" y1="158" x2="100" y2="158"/>
          <!-- Connect to Stage 2 (+) -->
          <line x1="160" y1="115" x2="235" y2="128"/>
          <text x="176" y="108" fill="#1a56db" stroke="none">vo1</text>
          <polygon points="235,85 235,145 292,115" fill="#f8fafc"/>
          <text x="240" y="104" fill="#dc2626" stroke="none" font-weight="bold">-</text>
          <text x="240" y="132" fill="#0e9f6e" stroke="none" font-weight="bold">+</text>
          <!-- R2 & Rf2 -->
          <line x1="235" y1="98" x2="215" y2="98"/><line x1="215" y1="98" x2="215" y2="160"/>
          <rect x="208" y="160" width="14" height="26" fill="#f8fafc"/>
          <line x1="215" y1="186" x2="215" y2="198"/><line x1="205" y1="198" x2="225" y2="198"/>
          <text x="155" y="178" fill="#0f172a" stroke="none">R2=${p(question, "R2")}</text>
          <line x1="215" y1="98" x2="215" y2="55"/><line x1="215" y1="55" x2="245" y2="55"/>
          <rect x="245" y="48" width="34" height="14" fill="#f8fafc"/>
          <line x1="279" y1="55" x2="305" y2="55"/><line x1="305" y1="55" x2="305" y2="115"/>
          <text x="235" y="42" fill="#0f172a" stroke="none">Rf2=${p(question, "Rf2")}</text>
          <line x1="292" y1="115" x2="335" y2="115"/><text x="337" y="119" fill="#0e9f6e" stroke="none" font-weight="bold">vo</text>
        `, "两级级联理想运放电路（第一级反相 + 第二级同相）");
      }
      return wrapSvg(`
        <polygon points="165,80 165,160 245,120" fill="#f8fafc"/>
        <text x="172" y="104" fill="#dc2626" stroke="none" font-weight="bold">-</text>
        <text x="172" y="144" fill="#0e9f6e" stroke="none" font-weight="bold">+</text>
        <line x1="40" y1="85" x2="80" y2="85"/><rect x="80" y="78" width="34" height="14" fill="#f8fafc"/>
        <line x1="114" y1="85" x2="145" y2="100"/><line x1="145" y1="100" x2="165" y2="100"/>
        <text x="18" y="89" fill="#1a56db" stroke="none">vi1</text><text x="80" y="72" fill="#0f172a" stroke="none">R1=${p(question, "R1")}</text>
        <line x1="40" y1="138" x2="80" y2="138"/><rect x="80" y="131" width="34" height="14" fill="#f8fafc"/>
        ${st === "opamp_summing" ? `
          <line x1="114" y1="138" x2="145" y2="100"/>
          <line x1="165" y1="140" x2="148" y2="140"/><line x1="148" y1="140" x2="148" y2="182"/><line x1="138" y1="182" x2="158" y2="182"/>
        ` : `
          <line x1="114" y1="138" x2="165" y2="138"/>
          <line x1="142" y1="138" x2="142" y2="160"/><rect x="135" y="160" width="14" height="26" fill="#f8fafc"/>
          <line x1="142" y1="186" x2="142" y2="198"/><line x1="132" y1="198" x2="152" y2="198"/>
          <text x="154" y="178" fill="#0f172a" stroke="none">R3=${p(question, "R3")}</text>
        `}
        <text x="18" y="142" fill="#1a56db" stroke="none">vi2</text><text x="80" y="126" fill="#0f172a" stroke="none">R2=${p(question, "R2")}</text>
        <!-- Rf -->
        <line x1="145" y1="100" x2="145" y2="48"/><line x1="145" y1="48" x2="185" y2="48"/>
        <rect x="185" y="41" width="40" height="14" fill="#f8fafc"/>
        <line x1="225" y1="48" x2="265" y2="48"/><line x1="265" y1="48" x2="265" y2="120"/>
        <text x="182" y="34" fill="#0f172a" stroke="none">Rf=${p(question, "Rf")}</text>
        <line x1="245" y1="120" x2="315" y2="120"/><text x="320" y="124" fill="#0e9f6e" stroke="none" font-weight="bold">vo</text>
      `, st === "opamp_summing" ? "理想运放双输入反相比例求和电路" : "理想运放差分比例（减法）运算电路");
    }

    // 7. 稳压二极管电路 & 桥式整流 & OCL 功放 & 负反馈 & 频率响应通用结构图
    if (st === "zener_regulator") {
      return wrapSvg(`
        <line x1="40" y1="60" x2="95" y2="60"/><rect x="95" y="52" width="44" height="16" fill="#f8fafc"/>
        <text x="95" y="45" fill="#0f172a" stroke="none">R=${p(question, "R")}</text>
        <line x1="139" y1="60" x2="285" y2="60"/>
        <text x="25" y="52" fill="#dc2626" stroke="none" font-weight="bold">Ui=${p(question, "Ui")}</text>
        <!-- Zener Dz -->
        <line x1="190" y1="60" x2="190" y2="105"/>
        <polygon points="190,105 178,128 202,128" fill="#eaf1ff"/>
        <line x1="176" y1="105" x2="204" y2="105"/><line x1="176" y1="105" x2="176" y2="112"/>
        <line x1="190" y1="128" x2="190" y2="175"/>
        <text x="122" y="122" fill="#1a56db" stroke="none">Uz=${p(question, "Uz")}</text>
        <!-- RL -->
        <line x1="270" y1="60" x2="270" y2="95"/><rect x="262" y="95" width="16" height="40" fill="#f8fafc"/>
        <line x1="270" y1="135" x2="270" y2="175"/>
        <text x="284" y="118" fill="#0f172a" stroke="none">RL=${p(question, "RL")}</text>
        <line x1="40" y1="175" x2="300" y2="175"/>
      `, "硅稳压管并联直流稳压电路");
    }

    if (st === "ocl_power_amp") {
      return wrapSvg(`
        <text x="155" y="20" fill="#dc2626" stroke="none" font-weight="bold">+Vcc=+${p(question, "Vcc")}</text>
        <line x1="185" y1="26" x2="185" y2="56"/>
        <circle cx="173" cy="74" r="18" stroke="#334155"/>
        <line x1="160" y1="62" x2="160" y2="86" stroke-width="2.2"/>
        <line x1="160" y1="68" x2="185" y2="56"/><line x1="160" y1="80" x2="185" y2="92"/>
        <line x1="185" y1="92" x2="185" y2="128"/>
        <circle cx="173" cy="146" r="18" stroke="#334155"/>
        <line x1="160" y1="134" x2="160" y2="158" stroke-width="2.2"/>
        <line x1="160" y1="140" x2="185" y2="128"/><line x1="160" y1="152" x2="185" y2="164"/>
        <line x1="185" y1="164" x2="185" y2="192"/>
        <text x="155" y="208" fill="#1a56db" stroke="none" font-weight="bold">-Vcc=-${p(question, "Vcc")}</text>
        <line x1="95" y1="74" x2="160" y2="74"/><line x1="95" y1="146" x2="160" y2="146"/><line x1="95" y1="74" x2="95" y2="146"/>
        <line x1="55" y1="110" x2="95" y2="110"/><text x="32" y="114" fill="#1a56db" stroke="none">vi</text>
        <!-- Load Speaker RL -->
        <line x1="185" y1="110" x2="275" y2="110"/>
        <line x1="275" y1="110" x2="275" y2="132"/><rect x="267" y="132" width="16" height="34" fill="#f8fafc"/>
        <line x1="275" y1="166" x2="275" y2="184"/><line x1="263" y1="184" x2="287" y2="184"/>
        <text x="289" y="152" fill="#0f172a" stroke="none">RL=${p(question, "RL")}</text>
      `, "双电源乙类互补对称 OCL 功率放大电路");
    }

    // 其余电路（桥式整流 / 电压串联负反馈 / 高低频等效模型）清晰框图
    return wrapSvg(`
      <rect x="85" y="45" width="190" height="82" rx="8" fill="#f8fafc" stroke="#1a56db"/>
      <text x="180" y="78" text-anchor="middle" fill="#0f295c" stroke="none" font-weight="bold" font-size="13">${esc(question.module_short || "模拟电子电路模型")}</text>
      <text x="180" y="102" text-anchor="middle" fill="#475569" stroke="none" font-size="11">${esc((question.title || "").split("（")[0])}</text>
      <line x1="28" y1="86" x2="85" y2="86"/><text x="25" y="78" fill="#1a56db" stroke="none">输入激励</text>
      <line x1="275" y1="86" x2="332" y2="86"/><text x="286" y="78" fill="#0e9f6e" stroke="none">响应输出</text>
      <rect x="115" y="148" width="130" height="36" rx="6" fill="#eff6ff" stroke="#93c5fd"/>
      <text x="180" y="170" text-anchor="middle" fill="#1e40af" stroke="none" font-size="11">SymPy 拓扑方程已建模</text>
      <line x1="295" y1="86" x2="295" y2="166"/><line x1="295" y1="166" x2="245" y2="166"/>
      <line x1="115" y1="166" x2="62" y2="166"/><line x1="62" y1="166" x2="62" y2="86"/>
    `, "电路拓扑与等效信号流图");
  }

  return { render: render };
})();
