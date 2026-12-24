/**
 * @file Render the average APY against the 1-year Treasury yield.
 */

(() => {
  "use strict";

  /** @type {Window & { MRJUPLEND?: Record<string, unknown> }} */
  const page = window;
  const ns = page.MRJUPLEND || (page.MRJUPLEND = {});

  /**
   * Find a required element by id.
   * @param {string} id
   * @returns {HTMLElement}
   */
  const requireElement = (id) => {
    const node = document.getElementById(id);
    if (!(node instanceof HTMLElement)) {
      throw new Error(`Missing element #${id}.`);
    }
    return node;
  };

  /**
   * Format an ISO day as Jun 18, 2026.
   * @param {string | null} day
   * @returns {string}
   */
  const formatDate = (day) => {
    if (!day) {
      return "\u2014";
    }
    const date = new Date(`${day}T00:00:00Z`);
    if (Number.isNaN(date.getTime())) {
      return day;
    }
    return date.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      timeZone: "UTC",
    });
  };

  /** Compact units for a USD value. */
  const USD_UNITS = [
    ["B", 1e9],
    ["M", 1e6],
    ["K", 1e3],
  ];

  /**
   * Format a USD value in a compact form.
   * @param {number} value
   * @returns {string}
   */
  const formatUsd = (value) => {
    for (const [suffix, size] of USD_UNITS) {
      if (Math.abs(value) >= size) {
        return "$" + (value / size).toFixed(2) + suffix;
      }
    }
    return "$" + value.toFixed(2);
  };

  /**
   * Return the USD size of one row, or null when it cannot count.
   * @param {SnapshotRow} row
   * @returns {number | null}
   */
  const weightOf = (row) => {
    const assets = row.totalAssets;
    const price = row.usdPrice;
    if (
      typeof assets !== "number" ||
      !Number.isFinite(assets) ||
      typeof price !== "number" ||
      !Number.isFinite(price)
    ) {
      return null;
    }
    const weight = assets * price;
    return weight > 0 ? weight : null;
  };

  /**
   * Return the USD weight of each row, largest first.
   * @param {SnapshotRow[]} rows
   * @returns {Array<{ symbol: string, usd: number, share: number }>}
   */
  const weightList = (rows) => {
    /** @type {Array<{ symbol: string, usd: number }>} */
    const items = [];
    let total = 0;
    for (const row of rows) {
      const usd = weightOf(row);
      if (usd === null) {
        continue;
      }
      items.push({ symbol: row.symbol, usd });
      total += usd;
    }
    items.sort((a, b) => b.usd - a.usd);
    return items.map((item) => ({
      symbol: item.symbol,
      usd: item.usd,
      share: (item.usd / total) * 100,
    }));
  };

  /**
   * Return the asset-weighted mean of the total APY values.
   * Each row counts by its USD size: total assets times USD price.
   * @param {SnapshotRow[]} rows
   * @returns {number | null}
   */
  const average = (rows) => {
    let weighted = 0;
    let weights = 0;
    for (const row of rows) {
      const apy = row.totalApy;
      const weight = weightOf(row);
      if (typeof apy !== "number" || !Number.isFinite(apy) || weight === null) {
        continue;
      }
      weighted += apy * weight;
      weights += weight;
    }
    return weights > 0 ? weighted / weights : null;
  };

  /**
   * Draw the weight list in the label tooltip.
   * @param {SnapshotRow[]} rows
   * @returns {void}
   */
  const renderWeights = (rows) => {
    const list = document.getElementById("benchmark-weights");
    if (!(list instanceof HTMLElement)) {
      return;
    }
    const nodes = weightList(rows).map((item) => {
      const line = document.createElement("li");
      line.className = "benchmark-stat__weight";
      const symbol = document.createElement("span");
      symbol.textContent = item.symbol;
      const value = document.createElement("span");
      value.textContent = `${formatUsd(item.usd)} ${item.share.toFixed(1)}%`;
      line.append(symbol, value);
      return line;
    });
    list.replaceChildren(...nodes);
  };

  /**
   * Format a percent value.
   * @param {number | null} value
   * @returns {string}
   */
  const percent = (value) =>
    value === null || !Number.isFinite(value) ? "\u2014" : `${value.toFixed(2)}%`;

  /**
   * Format a percent with a plus sign for zero and above.
   * @param {number | null} value
   * @returns {string}
   */
  const signedPercent = (value) =>
    value === null ? "\u2014" : `${value >= 0 ? "+" : ""}${percent(value)}`;

  /**
   * Draw the benchmark values.
   * @param {SnapshotRow[]} rows
   * @param {{ value: number | null, date: string | null }} bond
   * @param {string | null} snapshotDay
   * @returns {void}
   */
  const render = (rows, bond, snapshotDay) => {
    const mean = average(rows);
    const spread = mean !== null && bond.value !== null ? mean - bond.value : null;

    renderWeights(rows);
    requireElement("benchmark-average").textContent = percent(mean);
    requireElement("benchmark-snapshot-date").textContent = snapshotDay
      ? `Snapshot ${formatDate(snapshotDay)}`
      : "\u2014";

    requireElement("benchmark-bond").textContent = percent(bond.value);
    requireElement("benchmark-bond-date").textContent = bond.date
      ? `Latest ${formatDate(bond.date)}`
      : "Unavailable";

    const spreadNode = requireElement("benchmark-spread");
    spreadNode.textContent = signedPercent(spread);
    spreadNode.classList.toggle("is-positive", spread !== null && spread >= 0);
    spreadNode.classList.toggle("is-negative", spread !== null && spread < 0);
  };

  ns.benchmark = { render };
})();
