import { DAY, timestamp } from "../utils/dates.js";

const INK = "#006f63";
const FONT = '"IBM Plex Sans", "Apple SD Gothic Neo", "Malgun Gothic", sans-serif';

// Label real sessions, including both endpoints. Time, not the row index,
// determines the horizontal position of every point.
function dateAxis(points, width, fmt) {
  const span = (points.at(-1)[0] - points[0][0]) / DAY;
  const count = Math.min(points.length, 6, Math.max(2, 1 + Math.floor((width - 96) / 84)));
  const dates = Array.from({ length: count }, (_, i) =>
    points[Math.round(i * (points.length - 1) / (count - 1))][0]);
  // Keep the first label and changes of month/year explicit, even on narrow screens.
  const labels = new Map(dates.map((time, index) => {
    const previous = dates[index - 1];
    if (span > 730) return [time, fmt.year(time)];
    if (span > 100) {
      const newYear = !index || fmt.year(previous) !== fmt.year(time);
      return [time, newYear ? fmt.month(time) : fmt.monthOnly(time)];
    }
    const newMonth = !index || fmt.month(previous) !== fmt.month(time);
    return [time, newMonth ? fmt.short(time) : fmt.dayOnly(time)];
  }));
  return {
    type: "time", min: "dataMin", max: "dataMax", minInterval: DAY,
    axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: false },
    axisLabel: {
      customValues: dates, formatter: (time) => labels.get(time) ?? fmt.short(time),
      hideOverlap: true, margin: 13, color: "#546665", fontSize: 13,
    },
  };
}

function rateScale(rows) {
  const rates = rows.map((row) => row.aud_krw);
  const low = Math.min(...rates);
  const high = Math.max(...rates);
  if (high === low) return { min: low - 1, max: high + 1, interval: 1 };
  // Round the bounds outwards to full tick intervals. This avoids a fractional
  // label squeezed between the last regular tick and the top of the plot.
  const step = Math.max(0.01, (high - low) / 4);
  const unit = 10 ** Math.floor(Math.log10(step));
  const interval = [1, 2, 2.5, 5, 10].find((n) => n * unit >= step) * unit;
  return {
    min: Math.floor(low / interval - 0.12) * interval,
    max: Math.ceil(high / interval + 0.12) * interval,
    interval,
  };
}

export function chartOptions(rows, fmt, width) {
  const points = rows.map((row) => [timestamp(row.date), row.aud_krw]);
  const tooltipText = (index) => fmt.date(rows[index].date) + "\n" + fmt.won(rows[index].aud_krw);
  return {
    animation: false,
    useUTC: true,
    textStyle: { fontFamily: FONT, fontSize: 12 },
    grid: { top: 14, left: 40, right: 62, bottom: 36, outerBoundsMode: "none" },
    xAxis: dateAxis(points, width, fmt),
    yAxis: {
      type: "value", position: "right", scale: true, ...rateScale(rows),
      axisLine: { show: false }, axisTick: { show: false },
      axisLabel: {
        formatter: new Intl.NumberFormat(fmt.locale, { maximumFractionDigits: 2 }).format,
        color: "#546665", margin: 12, fontSize: 13,
      },
      splitLine: { lineStyle: { color: "#e1e8e6", type: "dashed" } },
    },
    tooltip: {
      trigger: "axis", confine: true, renderMode: "richText", transitionDuration: 0,
      backgroundColor: "#142d2a", borderWidth: 0, padding: [8, 12],
      textStyle: { fontFamily: FONT, color: "#fff", fontSize: 13, lineHeight: 21 },
      axisPointer: { snap: true, lineStyle: { color: "#77968f", type: "dashed" } },
      formatter: ([entry]) => tooltipText(entry.dataIndex),
    },
    series: [{
      type: "line", data: points, showSymbol: false, smooth: false,
      symbol: "circle", symbolSize: 7, itemStyle: { color: INK },
      lineStyle: { color: INK, width: 2.4, join: "round" },
      areaStyle: {
        origin: "start",
        color: {
          type: "linear", x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: "rgba(0, 119, 101, 0.14)" },
            { offset: 1, color: "rgba(0, 119, 101, 0)" },
          ],
        },
      },
      markPoint: {
        silent: true, symbol: "circle", symbolSize: 10, label: { show: false },
        itemStyle: { color: INK, borderColor: "#fff", borderWidth: 2 },
        data: [{ coord: points.at(-1) }],
      },
    }],
  };
}

export function createChart(container, slider) {
  const chart = globalThis.echarts.init(container, null, { renderer: "svg" });
  let rows;
  let fmt;
  let index;
  function draw() {
    if (!rows || !container.clientWidth) return;
    chart.resize();
    chart.setOption(chartOptions(rows, fmt, container.clientWidth), { notMerge: true });
  }

  function inspect(next, show = true) {
    index = Math.max(0, Math.min(rows.length - 1, next));
    const row = rows[index];
    slider.setAttribute("aria-valuenow", index + 1);
    slider.setAttribute("aria-valuetext", fmt.date(row.date) + ", " + fmt.won(row.aud_krw));
    if (show) chart.dispatchAction({ type: "showTip", seriesIndex: 0, dataIndex: index });
  }

  const hide = () => chart.dispatchAction({ type: "hideTip" });
  slider.addEventListener("focus", () => inspect(index));
  slider.addEventListener("blur", hide);
  slider.addEventListener("keydown", (event) => {
    if (event.key === "Escape") return hide();
    const positions = {
      ArrowLeft: index - 1, ArrowRight: index + 1, ArrowDown: index - 1, ArrowUp: index + 1,
      Home: 0, End: rows.length - 1,
    };
    if (!Object.hasOwn(positions, event.key)) return;
    event.preventDefault();
    inspect(positions[event.key]);
  });
  const observer = new ResizeObserver(draw);
  observer.observe(container);

  return (period, format) => {
    rows = period;
    fmt = format;
    slider.setAttribute("aria-valuemax", rows.length);
    inspect(rows.length - 1, false);
    draw();
  };
}
