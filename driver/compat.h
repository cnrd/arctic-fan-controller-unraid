/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef ARCTIC_FAN_CONTROLLER_COMPAT_H
#define ARCTIC_FAN_CONTROLLER_COMPAT_H

#include <linux/device.h>
#include <linux/dma-mapping.h>

/* The driver uses the two-argument form with the default GFP_KERNEL flags. */
#ifndef devm_kzalloc_obj
#define devm_kzalloc_obj(dev, obj) devm_kzalloc((dev), sizeof(obj), GFP_KERNEL)
#endif

#ifndef __dma_from_device_group_begin
#define __dma_from_device_group_begin()
#endif

#ifndef __dma_from_device_group_end
#define __dma_from_device_group_end()
#endif

#endif
