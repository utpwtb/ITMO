# 绘制光谱图，并导出 PNG、CSV、JSON 及保存绝对浮点数据的 NPZ。
import csv
import json
from dataclasses import asdict
from pathlib import Path
import numpy as np
from PIL import Image
from .core.color_conversion import scene_rgb
from .core.spectral import load_tables
from .reconstruction import GAUSSIAN_CENTERS_NM, GAUSSIAN_SIGMAS_NM


# 绘制各光源的原始与重建光谱辐射强度，以及球面光谱反射率。
def spectral_figure(data):
    from matplotlib.figure import Figure
    figure = Figure(figsize=(9, 5), layout="constrained")
    ax, material = figure.subplots(1, 2, width_ratios=(3, 2))
    wavelengths = load_tables().wavelengths
    light_spectra = zip(data["scene"].lights, data["original_spd"], data["recovered"])
    for i, (light, original, recovered) in enumerate(light_spectra, start=1):
        # 两条谱都乘以同一光源的 I₀，以保留重建前后的绝对幅值差异。
        intensity = light.intensity_w_sr
        ax.plot(wavelengths, intensity * original, label=f"L{i}: исходный спектр")
        ax.plot(wavelengths, intensity * recovered, "--", label=f"L{i}: восстановленный спектр")
    ax.set(xlabel="Длина волны, нм", ylabel="Спектральная сила излучения, Вт/(ср·нм)",
           title="Спектры источников вдоль осей излучения")
    ax.legend(fontsize=8)
    material.plot(wavelengths, data["scene"].reflectance, color="seagreen")
    material.set(xlabel="Длина волны, нм", ylabel=r"Коэффициент отражения $k_d(\lambda)$",
                 title="Спектральное отражение сферы",
                 xlim=(wavelengths[0], wavelengths[-1]), ylim=(0, 1.05))
    return figure


# 将当前已计算的结果保存到指定目录，并返回导出的元数据。
def save(data, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    # 保存统一显示增益后的三张 8 位图片；绝对数值另存到 NPZ。
    for name, image in zip(("image_A", "image_1", "image_2"), data["images"]):
        Image.fromarray(image).save(directory / (name + ".png"))
    t, r, scene = load_tables(), data["result"], data["scene"]
    rows = []
    # 逐波长记录各光源的原始值、重建值和差值。
    for j, wavelength in enumerate(t.wavelengths):
        reflectance = scene.reflectance[j]
        row = {"wavelength_nm": int(wavelength), "kd_original": reflectance, "kd_reconstructed": reflectance}
        for i, (original, recovered) in enumerate(zip(data["original_spd"], data["recovered"])):
            row.update({f"light_{i+1}_original": original[j], f"light_{i+1}_reconstructed": recovered[j],
                        f"light_{i+1}_error": recovered[j]-original[j]})
        rows.append(row)
    for name, records in (("spectra_comparison.csv", rows), ("three_points.csv", r["control_points"])):
        with (directory / name).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=records[0])
            writer.writeheader()
            writer.writerows(records)
    # 保留光谱立方体、XYZ、RGB、亮度及 mask，避免只保存 PNG 丢失物理量。
    np.savez_compressed(directory / "absolute_data.npz", spectral_A=r["spectral"],
        xyz_A=r["xyz"], rgb_A=r["rgb1"], mask=r["mask"], wavelengths_nm=t.wavelengths,
        radiance_A=r["radiance"], luminance_A=r["luminance1"],
        recovered_spd=data["recovered"], input_rgb=data["input_rgb"])
    # 记录场景输入、物理单位、算法来源和显示约定，便于复现实验。
    metadata = dict(parameters=asdict(scene), input_rgb=data["input_rgb"].tolist(),
        method="lecture 4 pp.37-42: C a = M RGB with three Gaussian basis functions",
        gaussian_basis={"centers_nm": GAUSSIAN_CENTERS_NM, "sigmas_nm": GAUSSIAN_SIGMAS_NM},
        material="Lambertian sphere with tabulated kd(lambda)",
        kd_rgb=scene_rgb(scene, t)[0].tolist(),
        units={"spectral_A":"W/(m^2 sr nm)", "radiance_A":"W/(m^2 sr)",
               "luminance_A":"cd/m^2 = 683Y", "rgb_A":"absolute signed CIE RGB 1931"},
        comparison=data["comparison"], spectrum_metrics=data["spectrum_metrics"],
        control_points=r["control_points"], statistics=r["statistics"], shared_gain=data["shared_gain"],
        comparison_policy="same sphere reflectance, input I0 scale, textbook Lambert model and shared exposure",
        theory_sources={"reconstruction":"mis_lect04_11.pdf pp.37-42, 3281.pdf printed p.66 Fig.4.6",
                        "lambert":"3281.pdf printed p.47 eq.(3.4.5.1)",
                        "CIE_RGB_TO_XYZ":"matrix coefficients from АКГ_лр4.docx on the scale of the XYZ-to-RGB matrix",
                        "XYZ_TO_CIE_RGB":"АКГ_лр4.docx (listed reverse matrix)",
                        "display":"3281.pdf p.77 sRGB matrix, mis_lect05_11.pdf pp.43-46 gamma 2.2"},
        monitor_policy="textbook XYZ->linear sRGB matrix, shared maximum, clip [0,1], gamma 1/2.2, round 255",
        energy_policy="Original SPD has unit integral. Reconstruction is NOT renormalized: XYZ only is constrained.",
        # 实际重建强度为输入 I₀ 乘以重建谱积分；重建谱不强制单位积分。
        reconstructed_intensity_w_sr=[light.intensity_w_sr * metric["integral"]
                                       for light, metric in zip(data["scene"].lights, data["spectrum_metrics"])],
        original_lab3_material="green, retained separately in reference_lab3, not a controlled comparison")
    (directory / "results.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    spectral_figure(data).savefig(directory / "spectra_comparison.png", dpi=150)
    return metadata
