/* SPDX-License-Identifier: BSD-2-Clause-Patent */
/* Copyright (C) 2026 The YouNiXNU Project */

#define QCOM_USB_DIAG_ENOTSUP (-45)

int
qcom_reset_request(int mode)
{
    if (mode != 0) {
        return QCOM_USB_DIAG_ENOTSUP;
    }
    register unsigned long x0 __asm__("x0") = 0x84000009ul;
    register unsigned long x1 __asm__("x1") = 0ul;
    register unsigned long x2 __asm__("x2") = 0ul;
    register unsigned long x3 __asm__("x3") = 0ul;
    __asm__ volatile(
        "dsb sy\n\tsmc #0\n\t"
        : "+r"(x0), "+r"(x1), "+r"(x2), "+r"(x3)
        :
        : "memory", "x4", "x5", "x6", "x7", "x8", "x9", "x10",
          "x11", "x12", "x13", "x14", "x15", "x16", "x17");
    return (int)x0;
}

int
fuxi_audio_diag_run(unsigned int step)
{
    (void)step;
    return QCOM_USB_DIAG_ENOTSUP;
}

unsigned int
fuxi_audio_diag_resources(void)
{
    return 0u;
}

unsigned int
fuxi_modem_diag_resources(void)
{
    return 0u;
}
