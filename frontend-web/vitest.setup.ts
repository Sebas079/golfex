import "@testing-library/jest-dom/vitest";

// jsdom no implementa el comportamiento modal de <dialog> (`showModal`).
// Lo emulamos para que Testing Library pueda consultar el contenido por rol.
// En el navegador real se usa el <dialog> nativo.
if (typeof HTMLDialogElement !== "undefined") {
  const prototype = HTMLDialogElement.prototype as HTMLDialogElement & {
    showModal?: () => void;
  };

  if (typeof prototype.showModal !== "function") {
    prototype.showModal = function showModal(this: HTMLDialogElement): void {
      this.setAttribute("open", "");
    };
  }

  if (typeof prototype.close !== "function") {
    prototype.close = function close(this: HTMLDialogElement): void {
      this.removeAttribute("open");
    };
  }
}
