<a id="top"></a>
<div align="center">

<img src="assets/logo.svg" width="88" alt="">

# Awesome Computed Tomography

**一份经过核验的 CT 重建研究精选列表**——涵盖 CT、CBCT 与显微 CT 的论文、工具包、数据集与基准。

[![Awesome](https://awesome.re/badge.svg)](https://awesome.re) [![Website](https://img.shields.io/badge/网站-computedtomography.org-3f51b5?style=flat-square)](https://computedtomography.org/) [![Papers](https://img.shields.io/badge/论文-744-555?style=flat-square)](#论文) [![License](https://img.shields.io/badge/许可-CC%20BY--NC--SA%204.0-555?style=flat-square)](#许可)

**[网站](https://computedtomography.org/)** · [论文](#论文) · [工具包与库](#工具包与库) · [数据集](#数据集) · [基准与挑战赛](#基准与挑战赛) · [学习资源](#学习资源) · [研究团队](#研究团队) · [知识图谱](#知识图谱) · [动态](https://computedtomography.org/zh/news/)

</div>

[EN](README.md) · **中文**

<div align="center">

| 744 篇论文 | 70 个工具包 | 90 个数据集 | 21 个基准 | 更新于 2027-01-02 |
| :-: | :-: | :-: | :-: | :-: |

</div>

覆盖稀疏视角、有限角、低剂量、金属伪影、能谱、锥束与 4D CT——从 FBP 与迭代求解器，到展开式网络、扩散先验、神经场与高斯溅射。每条论文链接均对照 Crossref、arXiv 或出版方记录核验。检索与筛选请使用 **[网站](https://computedtomography.org/)**。

## 论文

| | | |
| --- | --- | --- |
| [综述与回顾](https://computedtomography.org/zh/topics/survey/) <sub>35</sub> | [经典与迭代重建](https://computedtomography.org/zh/topics/classical/) <sub>92</sub> | [稀疏视角 CT](https://computedtomography.org/zh/topics/sparse-view/) <sub>247</sub> |
| [有限角层析](https://computedtomography.org/zh/topics/limited-angle/) <sub>75</sub> | [内部、感兴趣区与截断重建](https://computedtomography.org/zh/topics/interior/) <sub>12</sub> | [低剂量 CT 去噪](https://computedtomography.org/zh/topics/low-dose/) <sub>144</sub> |
| [金属伪影校正](https://computedtomography.org/zh/topics/metal-artifact/) <sub>62</sub> | [能谱与双能 CT](https://computedtomography.org/zh/topics/spectral/) <sub>48</sub> | [锥束 CT](https://computedtomography.org/zh/topics/cbct/) <sub>126</sub> |
| [螺旋与多层 CT](https://computedtomography.org/zh/topics/helical/) <sub>8</sub> | [动态与 4D CT](https://computedtomography.org/zh/topics/dynamic/) <sub>34</sub> | [散射校正](https://computedtomography.org/zh/topics/scatter/) <sub>12</sub> |
| [几何标定与运动补偿](https://computedtomography.org/zh/topics/geometry/) <sub>35</sub> | [深度展开与基于模型的学习](https://computedtomography.org/zh/topics/unrolling/) <sub>87</sub> | [自监督与免训练方法](https://computedtomography.org/zh/topics/self-supervised/) <sub>67</sub> |
| [扩散与生成式先验](https://computedtomography.org/zh/topics/diffusion/) <sub>95</sub> | [隐式神经表示](https://computedtomography.org/zh/topics/inr/) <sub>36</sub> | [高斯溅射](https://computedtomography.org/zh/topics/gaussian/) <sub>39</sub> |
| [其他主题](https://computedtomography.org/zh/?topic=other) <sub>55</sub> | [相关工作：重建之外](https://computedtomography.org/zh/?topic=related) <sub>25</sub> |  |

## 工具包与库

[在网站上浏览全部 70 条](https://computedtomography.org/zh/?tab=toolkits)

## 数据集

[在网站上浏览全部 90 条](https://computedtomography.org/zh/?tab=datasets)

## 基准与挑战赛

[在网站上浏览全部 21 条](https://computedtomography.org/zh/?tab=benchmarks)

## 学习资源

[在网站上浏览全部 35 条](https://computedtomography.org/zh/?tab=learning)

## 研究团队

[在网站上浏览全部 25 条](https://computedtomography.org/zh/?tab=teams)

## 知识图谱

把整个库画成一张关系网，按类拆成加载很快的小页：团队骨架、数据集与使用它们的论文，以及每个主题一张图——全部由上面的条目投影生成，并以 OpenAlex 的作者与引用数据富集。[打开知识图谱](https://computedtomography.org/zh/graph/)

## 联系方式

本列表由 [cslht11](https://github.com/cslht11) 策展并维护，不接受拉取请求。如有疑问、勘误，或希望增删某篇论文，请提交 [issue](https://github.com/cslht11/awesome-computed-tomography/issues) 或发送邮件至 **[heitieya@163.com](mailto:heitieya@163.com)**。

## 许可

内容（`data/`、本 README 与生成的页面）采用 [CC BY-NC-SA 4.0](LICENSE-content) 许可：

- **署名**：使用时请注明出处。
- **非商业性使用**：不得用于商业用途，如需商用请先联系。
- **相同方式共享**：改编作品须以相同许可发布。

代码（`scripts/`、`web/`、`.github/`、`assets/`、`site.config.yml`）采用 [MIT](LICENSE) 许可，其中构建时复制进 `site/` 的前端脚本同样属于 MIT。表格中的许可列描述的是**那些项目自身**而非本列表；每条条目都只是指向论文的链接，从不复制论文内容。
