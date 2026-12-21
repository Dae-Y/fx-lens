import { timestamp } from "../utils/dates.js";

export const copy = {
  ko: {
    weekly: "주간 경제 발표",
    decisionCredit: "결정문", // summary-only
    bok: "한국은행",
    loadingWeek: "발표 자료를 불러오는 중입니다.",
    noWeek: "아직 확인된 주간 자료가 없습니다.",
    weekFailed: "주간 자료를 불러오지 못했습니다.",
    olderWeek: "이전 주 자료",
    partialWeek: "일부 출처만 확인했습니다.",
    noReleases: "이번 기간에 관련 발표가 없었습니다.",
    demoWeek: "예시 자료 · 원문 링크 없음",
    checked: (day) => day + " 확인",
    later: (day) => "* " + day + " 환율 기준 시점 이후 발표",
    weekMove: (dates, change) => "주간 변동 · " + dates + " · A$1당 " + change,
    releases: {
      decision: "통화정책 결정", statement: "통화정책 성명", minutes: "금통위 의사록",
      baseRate: "기준금리", policy: "통화정책 자료", statistics: "경제통계 자료",
      payments: "국제수지", income: "국민소득", tradePrices: "수출입물가",
      liquidity: "통화량과 유동성", labour: "고용동향",
    },
    noWeekMove: "비교할 환율 관측일이 부족합니다.",
    language: "언어 선택",
    demo: "예시 데이터",
    preview: "BNM 로컬 미리보기", // local-only
    asOf: (day) => day + " 기준",
    loading: "환율을 불러오는 중입니다.",
    unavailable: "아직 공개된 환율이 없습니다.",
    failed: "환율을 불러올 수 없습니다.",
    retry: "다시 시도",
    stale: "마지막 발표 후 일주일이 지났습니다. 기준일을 확인하세요.",
    heading: "호주 달러당 원화",
    unit: "원",
    up: "상승",
    down: "하락",
    flat: "보합",
    since: (day) => day + " 대비",
    single: "비교할 이전 환율이 없습니다.",
    range: "비교 기간",
    ranges: ["직전 발표일", "1주", "1개월", "3개월", "6개월", "1년", "5년", "전체 기간"],
    table: "표 보기",
    chart: "차트 보기",
    day: "날짜",
    chartLabel: "일별 환율",
    chartHint: "좌우 방향키로 날짜별 환율을 확인하세요. Home과 End로 처음과 끝으로 이동합니다.",
    low: "기간 최저",
    high: "기간 최고",
    pairs: "환율 변동 분석",
    period: (start, end) => `${start}부터 ${end}까지`,
    currency: "통화",
    vsUsd: "미 달러 대비",
    perDollar: "A$1당 기여도",
    aud: "호주 달러",
    krw: "원화",
    explanations: {
      flat: "두 통화 모두 미 달러 대비 변동이 없었습니다.",
      audUp: "호주 달러만 강해져 A$1의 원화 가치가 올랐습니다.",
      audDown: "호주 달러만 약해져 A$1의 원화 가치가 내렸습니다.",
      wonUp: "원화만 강해져 A$1로 받는 원화가 줄었습니다.",
      wonDown: "원화만 약해져 A$1로 받는 원화가 늘었습니다.",
      bothLift: "호주 달러 강세와 원화 약세가 모두 환율을 끌어올렸습니다.",
      bothLower: "호주 달러 약세와 원화 강세가 모두 환율을 끌어내렸습니다.",
      audStrength: "두 통화 모두 강세였지만 호주 달러가 더 많이 올라 환율이 상승했습니다.",
      wonStrength: "두 통화 모두 강세였지만 원화가 더 많이 올라 환율이 하락했습니다.",
      audWeakness: "두 통화 모두 약세였지만 호주 달러가 더 많이 내려 환율이 하락했습니다.",
      wonWeakness: "두 통화 모두 약세였지만 원화가 더 많이 내려 환율이 상승했습니다.",
      offset: "두 통화의 움직임이 서로 상쇄돼 환율은 그대로입니다.",
      nearOffset: "두 통화의 움직임이 거의 상쇄돼 환율 변동은 0.01원 미만입니다.",
      small: "두 통화의 움직임을 합쳐도 환율 변동은 0.01원 미만입니다.",
    },
    audUsd: "A$1당 미국 달러",
    usdKrw: "US$1당 원화",
    previous: "시작일",
    amount: "호주 달러 금액",
    quick: "호주 달러 금액 선택",
    basis: "비교 기준",
    startRate: (day, rate) => `시작일 ${day} (${rate})`,
    custom: "직접 입력",
    reference: "A$1당 비교 환율",
    converted: "기준일 환산액",
    comparison: "시작일 환산액",
    customValue: "입력 환율 환산액",
    difference: "차이",
    invalid: "0보다 크고 10억 이하인 금액을 소수 둘째 자리까지 입력하세요.",
    invalidReference: "비교 환율은 0보다 크고 1,000,000원 이하인 숫자로 소수 여덟째 자리까지 입력하세요.",
    fees: "환전 수수료와 마진은 제외한 금액입니다.",
    simulator: "목표 환율 계산기",
    conditional: "두 환율을 곱해 A$1의 원화 가치를 계산합니다. 입력값을 바꿔 보는 가정이며 전망이 아닙니다.",
    implied: "가정한 A$1의 가치",
    reset: "기준일 환율로 초기화",
    invalidSimulation: "두 환율 모두 0보다 크고 1,000,000 이하인 숫자로 소수 여덟째 자리까지 입력하세요.",
    targetHint: "입력한 환율 중 하나를 고정할 때 목표에 필요한 다른 환율",
    target: "목표 환율",
    holdKrw: "USD/KRW 고정",
    holdAud: "AUD/USD 고정",
    history: "선택 기간 내 환율 위치",
    rank: (value) => `백분위 ${value}`,
    window: (dates, count) => `${dates} · 관측일 ${count}일`,
    rankMethod: "백분위가 100에 가까울수록 선택한 기간 중 A$1의 원화 가치가 높은 편입니다. 기준일보다 환율이 낮았던 일수에 같은 환율이었던 일수의 절반을 더하고, 기준일을 포함한 전체 관측일 수로 나눠 100을 곱합니다.",
    method: "데이터와 계산 방법",
    demoNote: "이 화면의 환율은 화면을 체험할 수 있도록 만든 가상의 평일 데이터입니다. 실제 환율이나 은행 영업일과 다를 수 있습니다.",
    publicNote: "FX Lens는 말레이시아 중앙은행이 현지 시각 정오에 고시한 중간환율로 교차환율을 계산합니다. 같은 날의 1호주 달러당 링깃을 1미국 달러당 링깃과 1원당 링깃으로 각각 나눕니다. 발표가 없는 날은 제외합니다.",
    calculation: "선택한 기간의 시작일에 환율이 없으면 그날보다 앞선 가장 가까운 날짜를 사용합니다. 직전 발표일(1D)은 바로 전 값과 비교합니다.",
    cross: "USD/KRW는 AUD/KRW를 AUD/USD로 나눕니다. 미 달러 대비 원화 등락률은 USD/KRW의 역수로 계산합니다. 원화가 강해지면 A$1로 받는 원화는 줄어듭니다.",
    attribution: "두 환율을 차례로 바꾸는 두 가지 순서에서 각 통화가 더하거나 뺀 금액을 평균합니다(샤플리 방식). 환율 변동을 나눠 본 값으로 경제적 원인을 알 수는 없습니다. 표시할 때 각각 반올림해 합계에 차이가 날 수 있습니다.",
    factors: (aud, krw) => `다른 환율을 시작일 값으로 고정하면 호주 달러만 변할 때 A$1은 ${aud}, 원화만 변할 때는 ${krw}입니다.`,
    shares: (aud, krw) => `같은 방향으로 움직인 두 기여액의 비중은 호주 달러 ${aud}, 원화 ${krw}입니다.`,
    coverage: "기간 내 백분위는 기준일을 포함해 관측일이 5일 이상일 때만 표시합니다.",
    privacy: "입력값은 이 기기에서만 계산합니다. 언어와 기간 선택만 브라우저에 저장합니다.",
  },
  en: {
    weekly: "Weekly economic releases",
    decisionCredit: "Decision statement", // summary-only
    bok: "Bank of Korea",
    loadingWeek: "Checking releases…",
    noWeek: "No verified edition yet.",
    weekFailed: "Couldn’t load the weekly releases.",
    olderWeek: "Earlier edition",
    partialWeek: "Partial coverage",
    noReleases: "No relevant releases that week",
    demoWeek: "Sample releases · Links disabled",
    checked: (day) => "Checked " + day,
    later: (day) => "* Published after the " + day + " rate was recorded.",
    weekMove: (dates, change) => "Weekly change · " + dates + " · " + change + " per A$1",
    releases: {
      decision: "Monetary policy decision", statement: "Monetary policy statement", minutes: "Monetary Policy Board minutes",
      baseRate: "Base rate", policy: "Monetary policy", statistics: "Economic statistics",
      payments: "Balance of payments", income: "National income", tradePrices: "Export and import prices",
      liquidity: "Money and liquidity", labour: "Labour force",
    },
    noWeekMove: "Too few observations to compare rates.",
    language: "Language",
    demo: "Demo data",
    preview: "BNM local preview", // local-only
    asOf: (day) => "As at " + day,
    loading: "Loading rates…",
    unavailable: "No rates have been published yet.",
    failed: "Rates couldn’t be loaded.",
    retry: "Try again",
    stale: "The last rate is over a week old. Check the date before using it.",
    heading: "Korean won per Australian dollar",
    unit: "KRW",
    up: "Up",
    down: "Down",
    flat: "Unchanged",
    since: (day) => "since " + day,
    single: "No earlier rate to compare.",
    range: "Comparison period",
    ranges: ["Previous session", "1 week", "1 month", "3 months", "6 months", "1 year", "5 years", "All dates"],
    table: "View table",
    chart: "View chart",
    day: "Date",
    chartLabel: "Daily exchange rate",
    chartHint: "Use the arrow keys to explore daily rates. Home and End jump to the first and last dates.",
    low: "Low",
    high: "High",
    pairs: "What moved AUD/KRW?",
    period: (start, end) => `${start} to ${end}`,
    currency: "Currency",
    vsUsd: "vs USD",
    perDollar: "Effect per A$1",
    aud: "AUD",
    krw: "KRW",
    explanations: {
      flat: "Neither currency changed against the US dollar.",
      audUp: "Only the Australian dollar strengthened, so A$1 was worth more won.",
      audDown: "Only the Australian dollar weakened, so A$1 was worth fewer won.",
      wonUp: "Only the won strengthened, so A$1 was worth fewer won.",
      wonDown: "Only the won weakened, so A$1 was worth more won.",
      bothLift: "A stronger Australian dollar and a weaker won both lifted AUD/KRW.",
      bothLower: "A weaker Australian dollar and a stronger won both lowered AUD/KRW.",
      audStrength: "Both currencies strengthened. The Australian dollar gained more, so AUD/KRW rose.",
      wonStrength: "Both currencies strengthened. The won gained more, so AUD/KRW fell.",
      audWeakness: "Both currencies weakened. The Australian dollar lost more, so AUD/KRW fell.",
      wonWeakness: "Both currencies weakened. The won lost more, so AUD/KRW rose.",
      offset: "The two effects cancelled out, leaving AUD/KRW unchanged.",
      nearOffset: "The two effects almost cancelled out. AUD/KRW moved by less than ₩0.01.",
      small: "The combined change in AUD/KRW was less than ₩0.01.",
    },
    audUsd: "US dollars per A$1",
    usdKrw: "Won per US$1",
    previous: "Start",
    amount: "Australian dollars",
    quick: "Choose an amount in Australian dollars",
    basis: "Compare with",
    startRate: (day, rate) => `Start of period · ${day} (${rate})`,
    custom: "Custom rate",
    reference: "Reference rate per A$1",
    converted: "Latest value",
    comparison: "Value at start",
    customValue: "At custom rate",
    difference: "Difference",
    invalid: "Enter an amount above zero and up to A$1 billion, with at most two decimal places.",
    invalidReference: "Enter a rate above zero and up to ₩1,000,000, with at most eight decimal places.",
    fees: "Amounts exclude fees and exchange rate margins.",
    simulator: "Target rate calculator",
    conditional: "Multiply the two rates to get the value of A$1 in won. Change the inputs to explore hypothetical rates. These are not forecasts.",
    implied: "Implied value of A$1",
    reset: "Reset to latest rates",
    invalidSimulation: "Enter both rates above zero and up to 1,000,000, with at most eight decimal places.",
    targetHint: "Rate needed to reach each target when the other input stays fixed",
    target: "Target",
    holdKrw: "Fixed USD/KRW",
    holdAud: "Fixed AUD/USD",
    history: "Where the rate sits in this period",
    rank: (value) => `Percentile rank ${value}`,
    window: (dates, count) => `${dates} · ${count} observations`,
    rankMethod: "Closer to 100 means A$1 is worth more won than usual for this period. We count days with lower rates, add half the days with equal rates, then divide by all observations including the latest and multiply by 100.",
    method: "Data and calculations",
    demoNote: "The demo uses synthetic weekday rates. Both the rates and trading dates may differ from actual market data.",
    publicNote: "FX Lens calculates cross rates from Bank Negara Malaysia’s noon middle rates (Malaysian time). We divide the ringgit value of A$1 by the ringgit values of US$1 and ₩1 from the same session. Days without a published rate are left out.",
    calculation: "If there’s no rate on the start date, we use the most recent rate before it. The 1D view compares the latest two sessions.",
    cross: "USD/KRW is AUD/KRW divided by AUD/USD. We use the inverse of USD/KRW to measure how the won changed against the US dollar. A stronger won means fewer won per A$1.",
    attribution: "We change the two rates in both possible orders and average each currency’s effect in won (the Shapley method). This splits the movement between currencies without identifying an economic cause. Figures are rounded separately for display and may not add up exactly.",
    factors: (aud, krw) => `Holding the other rate at its starting value, A$1 would be worth ${aud} if only the Australian dollar moved, or ${krw} if only the won moved.`,
    shares: (aud, krw) => `Both effects went the same way. The Australian dollar accounted for ${aud} of the change and the won for ${krw}.`,
    coverage: "We show a percentile rank for periods with at least five observations, including the latest.",
    privacy: "Calculations run on this device. Only your language and selected period are saved in your browser.",
  },
};

export function chooseLanguage(saved, locale) {
  if (Object.hasOwn(copy, saved)) return saved;
  return /^ko(-|$)/i.test(locale) ? "ko" : "en";
}

export function formatters(language) {
  const ko = language === "ko";
  const locale = ko ? "ko-KR" : "en-AU";
  const date = (options) => new Intl.DateTimeFormat(locale, { timeZone: "UTC", ...options }).format;
  const full = date({ year: "numeric", month: "short", day: "numeric" });
  const numeric = date({ year: "numeric", month: "2-digit", day: "2-digit" });
  const short = date({ month: "short", day: "numeric" });
  const dayOnly = date({ day: "numeric" });
  const monthOnly = date({ month: "short" });
  const month = date({ year: "numeric", month: "short" });
  const year = date({ year: "numeric" });
  const interval = (first, last, comparison = false) => {
    const from = timestamp(first);
    const to = timestamp(last);
    const separator = comparison ? " → " : "–";
    if (first.slice(0, 4) !== last.slice(0, 4)) return full(from) + separator + full(to);
    const sameMonth = first.slice(0, 7) === last.slice(0, 7);
    const outer = comparison ? short : full;
    const inner = sameMonth ? dayOnly : short;
    return ko ? outer(from) + separator + inner(to) : inner(from) + separator + outer(to);
  };
  const fixed = (digits) => new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format;
  const integer = fixed(0);
  const small = new Intl.NumberFormat(locale, { maximumSignificantDigits: 2 }).format;
  const rate = (digits) => {
    const format = fixed(digits);
    const halfUnit = 0.5 * 10 ** -digits;
    return (value) => value > 0 && value < halfUnit ? small(value) : format(value);
  };
  const number = rate(2);
  const sign = (value) => value > 0 ? "+" : value < 0 ? "−" : "";
  const won = (value, digits = 2) => {
    const formatted = digits === 0 ? integer(value) : number(value);
    return ko ? formatted + "원" : "₩" + formatted;
  };
  return {
    locale, number, integer, decimal: fixed(1), usd: rate(4), won, year, month, short, dayOnly, monthOnly,
    date: (day) => full(timestamp(day)),
    interval,
    compactDate: (day) => ko ? day.replaceAll("-", ".") : numeric(timestamp(day)),
    day: (day) => short(timestamp(day)),
    signedWon: (value, digits) => {
      const prefix = digits === 0 && Math.abs(value) < 0.5 ? "" : sign(value);
      return prefix + won(Math.abs(value), digits);
    },
    percent: (value) => sign(value) + number(Math.abs(value) * 100) + "%",
  };
}
