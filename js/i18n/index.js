import { timestamp } from "../utils/dates.js";

export const copy = {
  ko: {
    language: "언어 선택",
    demo: "예시 데이터",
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
    pairs: "미국 달러 기준 환율",
    audUsd: "A$1당 미국 달러",
    usdKrw: "US$1당 원화",
    previous: "비교일",
    amount: "호주 달러 금액",
    converted: "기준일 환산액",
    comparison: "비교일 환산액",
    difference: "차이",
    invalid: "0보다 크고 10억 이하인 금액을 소수 둘째 자리까지 입력하세요.",
    fees: "환전 수수료와 마진은 제외한 금액입니다.",
    weekly: "주간 소식",
    emptyNews: "등록된 소식이 없습니다.",
    method: "데이터와 계산 방법",
    demoNote: "이 화면의 환율은 화면을 체험할 수 있도록 만든 가상의 평일 데이터입니다. 실제 환율이나 은행 영업일과 다를 수 있습니다.",
    publicNote: "발표일이 같은 두 환율을 사용하며, 발표가 없는 날에는 새 값을 만들지 않습니다.",
    calculation: "선택한 기간의 시작일에 환율이 없으면 그날보다 앞선 가장 가까운 날짜를 사용합니다. 직전 발표일(1D)은 바로 전 값과 비교합니다.",
    cross: "미국 달러당 원화는 AUD/KRW를 AUD/USD로 나눈 값입니다. 반올림은 화면에 표시할 때만 적용합니다.",
    privacy: "금액은 이 기기에서만 계산합니다. 언어와 기간 선택만 브라우저에 저장합니다.",
  },
  en: {
    language: "Language",
    demo: "Demo data",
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
    pairs: "USD exchange rates",
    audUsd: "US dollars per A$1",
    usdKrw: "Won per US$1",
    previous: "Comparison",
    amount: "Australian dollars",
    converted: "Latest value",
    comparison: "Earlier value",
    difference: "Difference",
    invalid: "Enter an amount above zero and up to A$1 billion, with at most two decimal places.",
    fees: "Amounts exclude fees and exchange rate margins.",
    weekly: "Weekly news",
    emptyNews: "No stories have been published.",
    method: "Data and calculations",
    demoNote: "The demo uses synthetic weekday rates. Both the rates and trading dates may differ from actual market data.",
    publicNote: "Each pair of rates comes from the same session. Days without a published rate are left out.",
    calculation: "If there’s no rate on the start date, we use the most recent rate before it. The 1D view compares the latest two sessions.",
    cross: "We divide AUD/KRW by AUD/USD to get the won per US dollar. Values are rounded only for display.",
    privacy: "Amounts are calculated on this device. Only your language and selected period are saved in your browser.",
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
  const short = date({ month: "short", day: "numeric" });
  const month = date({ year: "numeric", month: "short" });
  const year = date({ year: "numeric" });
  const fixed = (digits) => new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
  }).format;
  const number = fixed(2);
  const integer = fixed(0);
  const sign = (value) => value > 0 ? "+" : value < 0 ? "−" : "";
  const won = (value, digits = 2) => {
    const formatted = digits === 0 ? integer(value) : number(value);
    return ko ? formatted + "원" : "₩" + formatted;
  };
  return {
    locale, number, integer, usd: fixed(4), won, year, month, short,
    date: (day) => full(timestamp(day)),
    day: (day) => short(timestamp(day)),
    signedWon: (value, digits) => sign(value) + won(Math.abs(value), digits),
    percent: (value) => sign(value) + number(Math.abs(value) * 100) + "%",
  };
}
