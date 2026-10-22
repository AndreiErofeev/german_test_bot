import "@testing-library/jest-dom/vitest";

// jsdom has no layout; its window.scrollTo only logs "Not implemented".
window.scrollTo = () => {};
