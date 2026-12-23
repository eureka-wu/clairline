/**
 * 全国 193+ 民航机场城市静默检索字典与智能排序引擎（纯前端静态参考，不入库、不主动展示未通航城市）
 * - 支持中文城市名、全拼、首字母简拼（如 bj/sh/tj/hz/gz/wlmq）、省份/省份简拼（zj/sc/xj）、IATA 三字码（含多机场 PEK/PKX, SHA/PVG, TFU/CTU）
 * - 智能权重排序：简拼/三字码精准命中 > 全拼/城市前缀 > 省份匹配 > 模糊包含
 * - 未通航城市识别：当搜索结果为空时，可静默识别出用户意图城市（如 tj -> 天津 TSN）并给出友好提示
 */
import { CITY_METADATA } from './city-meta.js';

// [城市名]: [主三字码(多机场用/分隔), 全拼, 简拼(多个用空格分隔), 省份, 省份简拼]
export const ALL_AIRPORT_INDEX = {
  '北京': ['PEK', 'beijing', 'bj sd', '北京', 'bj'],
  '北京大兴': ['PKX', 'beijingdaxing', 'bjdx bj dx', '北京', 'bj'],
  '上海': ['PVG', 'shanghai', 'sh pd', '上海', 'sh'],
  '上海虹桥': ['SHA', 'shanghaihongqiao', 'shhq sh hq', '上海', 'sh'],
  '天津': ['TSN', 'tianjin', 'tj', '天津', 'tj'],
  '重庆': ['CKG', 'chongqing', 'cq', '重庆', 'cq'],
  '杭州': ['HGH', 'hangzhou', 'hz', '浙江', 'zj'],
  '宁波': ['NGB', 'ningbo', 'nb', '浙江', 'zj'],
  '温州': ['WNZ', 'wenzhou', 'wz', '浙江', 'zj'],
  '嘉兴': ['JNH/JXS', 'jiaxing', 'jx', '浙江', 'zj'],
  '义乌': ['YIW', 'yiwu', 'yw', '浙江', 'zj'],
  '台州': ['HYN', 'taizhou', 'tz', '浙江', 'zj'],
  '舟山': ['HSN', 'zhoushan', 'zs', '浙江', 'zj'],
  '衢州': ['JUZ', 'quzhou', 'qz', '浙江', 'zj'],
  '广州': ['CAN', 'guangzhou', 'gz', '广东', 'gd'],
  '深圳': ['SZX', 'shenzhen', 'sz', '广东', 'gd'],
  '珠海': ['ZUH', 'zhuhai', 'zh', '广东', 'gd'],
  '揭阳': ['SWA', 'jieyang', 'jy cs', '广东', 'gd'],
  '湛江': ['ZHA', 'zhanjiang', 'zj', '广东', 'gd'],
  '惠州': ['HUZ', 'huizhou', 'hz', '广东', 'gd'],
  '梅州': ['MXZ', 'meizhou', 'mz', '广东', 'gd'],
  '韶关': ['HSC', 'shaoguan', 'sg', '广东', 'gd'],
  '南京': ['NKG', 'nanjing', 'nj', '江苏', 'js'],
  '无锡': ['WUX', 'wuxi', 'wx', '江苏', 'js'],
  '常州': ['CZX', 'changzhou', 'cz', '江苏', 'js'],
  '徐州': ['XUZ', 'xuzhou', 'xz', '江苏', 'js'],
  '南通': ['NTG', 'nantong', 'nt', '江苏', 'js'],
  '扬州': ['YTY', 'yangzhou', 'yz', '江苏', 'js'],
  '盐城': ['YNZ', 'yancheng', 'yc', '江苏', 'js'],
  '淮安': ['HIA', 'huaian', 'ha', '江苏', 'js'],
  '连云港': ['LYG', 'lianyungang', 'lyg', '江苏', 'js'],
  '成都天府': ['TFU', 'chengdutianfu', 'cdtf cd tf', '四川', 'sc'],
  '成都双流': ['CTU', 'chengdushuangliu', 'cdsl cd sl', '四川', 'sc'],
  '绵阳': ['MIG', 'mianyang', 'my', '四川', 'sc'],
  '宜宾': ['YBP', 'yibin', 'yb', '四川', 'sc'],
  '西昌': ['XIC', 'xichang', 'xc', '四川', 'sc'],
  '泸州': ['LZO', 'luzhou', 'lz', '四川', 'sc'],
  '达州': ['DZH/DAX', 'dazhou', 'dz', '四川', 'sc'],
  '巴中': ['BZX', 'bazhong', 'bz', '四川', 'sc'],
  '南充': ['NAO', 'nanchong', 'nc', '四川', 'sc'],
  '广元': ['GYS', 'guangyuan', 'gy', '四川', 'sc'],
  '攀枝花': ['PZI', 'panzhihua', 'pzh', '四川', 'sc'],
  '稻城': ['DCY', 'daocheng', 'dc', '四川', 'sc'],
  '九寨沟': ['JZH', 'jiuzhaigou', 'jzg', '四川', 'sc'],
  '万州': ['WXN', 'wanzhou', 'wz', '重庆', 'cq'],
  '黔江': ['JIQ', 'qianjiang', 'qj', '重庆', 'cq'],
  '武汉': ['WUH', 'wuhan', 'wh', '湖北', 'hb'],
  '恩施': ['ENH', 'enshi', 'es', '湖北', 'hb'],
  '襄阳': ['XFN', 'xiangyang', 'xy', '湖北', 'hb'],
  '荆州': ['SHS', 'jingzhou', 'jz', '湖北', 'hb'],
  '十堰': ['WDS', 'shiyan', 'sy', '湖北', 'hb'],
  '宜昌': ['YIH', 'yichang', 'yc', '湖北', 'hb'],
  '鄂州': ['EHU', 'ezhou', 'ez', '湖北', 'hb'],
  '长沙': ['CSX', 'changsha', 'cs', '湖南', 'hn'],
  '张家界': ['DYG', 'zhangjiajie', 'zjj', '湖南', 'hn'],
  '衡阳': ['HNY', 'hengyang', 'hy', '湖南', 'hn'],
  '常德': ['CGD', 'changde', 'cd', '湖南', 'hn'],
  '怀化': ['HJJ', 'huaihua', 'hh', '湖南', 'hn'],
  '永州': ['LLF', 'yongzhou', 'yz', '湖南', 'hn'],
  '邵阳': ['WGN', 'shaoyang', 'sy', '湖南', 'hn'],
  '郴州': ['HCZ', 'chenzhou', 'cz', '湖南', 'hn'],
  '岳阳': ['YYA', 'yueyang', 'yy', '湖南', 'hn'],
  '西安': ['XIY', 'xian', 'xa', '陕西', 'sx'],
  '延安': ['ENY', 'yanan', 'ya', '陕西', 'sx'],
  '榆林': ['UYN', 'yulin', 'yl', '陕西', 'sx'],
  '汉中': ['HZG', 'hanzhong', 'hz', '陕西', 'sx'],
  '安康': ['AKA', 'ankang', 'ak', '陕西', 'sx'],
  '郑州': ['CGO', 'zhengzhou', 'zz', '河南', 'hn'],
  '洛阳': ['LYA', 'luoyang', 'ly', '河南', 'hn'],
  '南阳': ['NNY', 'nanyang', 'ny', '河南', 'hn'],
  '信阳': ['XAI', 'xinyang', 'xy', '河南', 'hn'],
  '昆明': ['KMG', 'kunming', 'km', '云南', 'yn'],
  '丽江': ['LJG', 'lijiang', 'lj', '云南', 'yn'],
  '西双版纳': ['JHG', 'xishuangbanna', 'xsbn bn', '云南', 'yn'],
  '芒市': ['LUM', 'mangshi', 'ms', '云南', 'yn'],
  '大理': ['DLU', 'dali', 'dl', '云南', 'yn'],
  '保山': ['BSD', 'baoshan', 'bs', '云南', 'yn'],
  '腾冲': ['TCZ', 'tengchong', 'tc', '云南', 'yn'],
  '昭通': ['ZAT', 'zhaotong', 'zt', '云南', 'yn'],
  '文山': ['WNH', 'wenshan', 'ws', '云南', 'yn'],
  '普洱': ['SYM', 'puer', 'pe', '云南', 'yn'],
  '临沧': ['LNJ', 'lincang', 'lc', '云南', 'yn'],
  '三亚': ['SYX', 'sanya', 'sy', '海南', 'hn'],
  '海口': ['HAK', 'haikou', 'hk', '海南', 'hn'],
  '琼海': ['BAR', 'qionghai', 'qh', '海南', 'hn'],
  '厦门': ['XMN', 'xiamen', 'xm', '福建', 'fj'],
  '福州': ['FOC', 'fuzhou', 'fz', '福建', 'fj'],
  '泉州': ['JJN', 'quanzhou', 'qz', '福建', 'fj'],
  '武夷山': ['WUS', 'wuyishan', 'wys', '福建', 'fj'],
  '三明': ['SQJ', 'sanming', 'sm', '福建', 'fj'],
  '合肥': ['HFE', 'hefei', 'hf', '安徽', 'ah'],
  '黄山': ['TXN', 'huangshan', 'hs', '安徽', 'ah'],
  '阜阳': ['FUG', 'fuyang', 'fy', '安徽', 'ah'],
  '池州': ['JUH', 'chizhou', 'cz', '安徽', 'ah'],
  '安庆': ['AQG', 'anqing', 'aq', '安徽', 'ah'],
  '芜湖': ['WHA', 'wuhu', 'wh', '安徽', 'ah'],
  '南昌': ['KHN', 'nanchang', 'nc', '江西', 'jx'],
  '赣州': ['KOW', 'ganzhou', 'gz', '江西', 'jx'],
  '井冈山': ['JGS', 'jinggangshan', 'jgs', '江西', 'jx'],
  '景德镇': ['JDZ', 'jingdezhen', 'jdz', '江西', 'jx'],
  '宜春': ['YIC', 'yichun', 'yc', '江西', 'jx'],
  '上饶': ['SQD', 'shangrao', 'sr', '江西', 'jx'],
  '九江': ['JIU', 'jiujiang', 'jj', '江西', 'jx'],
  '济南': ['TNA', 'jinan', 'jn', '山东', 'sd'],
  '青岛': ['TAO', 'qingdao', 'qd', '山东', 'sd'],
  '烟台': ['YNT', 'yantai', 'yt', '山东', 'sd'],
  '威海': ['WEH', 'weihai', 'wh', '山东', 'sd'],
  '潍坊': ['WEF', 'weifang', 'wf', '山东', 'sd'],
  '临沂': ['LYI', 'linyi', 'ly', '山东', 'sd'],
  '菏泽': ['HZA', 'heze', 'hz', '山东', 'sd'],
  '东营': ['DOY', 'dongying', 'dy', '山东', 'sd'],
  '济宁': ['JNG', 'jining', 'jn', '山东', 'sd'],
  '日照': ['RIZ', 'rizhao', 'rz', '山东', 'sd'],
  '石家庄': ['SJW', 'shijiazhuang', 'sjz', '河北', 'hb'],
  '邯郸': ['HDG', 'handan', 'hd', '河北', 'hb'],
  '秦皇岛': ['BPE', 'qinhuangdao', 'qhd', '河北', 'hb'],
  '唐山': ['TVS', 'tangshan', 'ts', '河北', 'hb'],
  '张家口': ['ZQZ', 'zhangjiakou', 'zjk', '河北', 'hb'],
  '承德': ['CDE', 'chengde', 'cd', '河北', 'hb'],
  '太原': ['TYN', 'taiyuan', 'ty', '山西', 'sx'],
  '大同': ['DAT', 'datong', 'dt', '山西', 'sx'],
  '运城': ['YCU', 'yuncheng', 'yc', '山西', 'sx'],
  '长治': ['CIH', 'changzhi', 'cz', '山西', 'sx'],
  '临汾': ['LFQ', 'linfen', 'lf', '山西', 'sx'],
  '吕梁': ['LLV', 'lvliang', 'll', '山西', 'sx'],
  '忻州': ['WUT', 'xinzhou', 'xz', '山西', 'sx'],
  '呼和浩特': ['HET', 'huhehaote', 'hhht', '内蒙古', 'nmg'],
  '海拉尔': ['HLD', 'hailaer', 'hle hlbe', '内蒙古', 'nmg'],
  '包头': ['BAV', 'baotou', 'bt', '内蒙古', 'nmg'],
  '赤峰': ['CIF', 'chifeng', 'cf', '内蒙古', 'nmg'],
  '鄂尔多斯': ['DSN', 'eerduosi', 'eeds', '内蒙古', 'nmg'],
  '通辽': ['TGO', 'tongliao', 'tl', '内蒙古', 'nmg'],
  '乌兰浩特': ['HLH', 'wulanhaote', 'wlht', '内蒙古', 'nmg'],
  '锡林浩特': ['XIL', 'xilinhaote', 'xlht', '内蒙古', 'nmg'],
  '满洲里': ['NZH', 'manzhouli', 'mzl', '内蒙古', 'nmg'],
  '巴彦淖尔': ['RLK', 'bayannaoer', 'byne', '内蒙古', 'nmg'],
  '乌海': ['WUA', 'wuhai', 'wh', '内蒙古', 'nmg'],
  '二连浩特': ['ERL', 'erlianhaote', 'elht', '内蒙古', 'nmg'],
  '阿尔山': ['YIE', 'aershan', 'aes', '内蒙古', 'nmg'],
  '沈阳': ['SHE', 'shenyang', 'sy', '辽宁', 'ln'],
  '大连': ['DLC', 'dalian', 'dl', '辽宁', 'ln'],
  '丹东': ['DDG', 'dandong', 'dd', '辽宁', 'ln'],
  '锦州': ['JNZ', 'jinzhou', 'jz', '辽宁', 'ln'],
  '朝阳': ['CHG', 'chaoyang', 'cy', '辽宁', 'ln'],
  '鞍山': ['AOG', 'anshan', 'as', '辽宁', 'ln'],
  '营口': ['YKH', 'yingkou', 'yk', '辽宁', 'ln'],
  '长春': ['CGQ', 'changchun', 'cc', '吉林', 'jl'],
  '通化': ['TNH', 'tonghua', 'th', '吉林', 'jl'],
  '延吉': ['YNJ', 'yanji', 'yj', '吉林', 'jl'],
  '长白山': ['NBS', 'changbaishan', 'cbs', '吉林', 'jl'],
  '松原': ['YSQ', 'songyuan', 'sy', '吉林', 'jl'],
  '白城': ['DBC', 'baicheng', 'bc', '吉林', 'jl'],
  '哈尔滨': ['HRB', 'haerbin', 'heb hrb', '黑龙江', 'hlj'],
  '鸡西': ['JXA', 'jixi', 'jx', '黑龙江', 'hlj'],
  '牡丹江': ['MDG', 'mudanjiang', 'mdj', '黑龙江', 'hlj'],
  '佳木斯': ['JMU', 'jiamusi', 'jms', '黑龙江', 'hlj'],
  '齐齐哈尔': ['NDG', 'qiqihaer', 'qqhe', '黑龙江', 'hlj'],
  '大庆': ['DQA', 'daqing', 'dq', '黑龙江', 'hlj'],
  '黑河': ['HEK', 'heihe', 'hh', '黑龙江', 'hlj'],
  '漠河': ['OHE', 'mohe', 'mh', '黑龙江', 'hlj'],
  '伊春': ['LDS', 'yichun', 'yc', '黑龙江', 'hlj'],
  '抚远': ['FYJ', 'fuyuan', 'fy', '黑龙江', 'hlj'],
  '贵阳': ['KWE', 'guiyang', 'gy', '贵州', 'gz'],
  '遵义': ['ZYI', 'zunyi', 'zy', '贵州', 'gz'],
  '茅台': ['WMT', 'maotai', 'mt', '贵州', 'gz'],
  '铜仁': ['TEN', 'tongren', 'tr', '贵州', 'gz'],
  '毕节': ['BFJ', 'bijie', 'bj', '贵州', 'gz'],
  '兴义': ['ACX', 'xingyi', 'xy', '贵州', 'gz'],
  '六盘水': ['LPF', 'liupanshui', 'lps', '贵州', 'gz'],
  '安顺': ['AVA', 'anshun', 'as', '贵州', 'gz'],
  '凯里': ['KJH', 'kaili', 'kl', '贵州', 'gz'],
  '荔波': ['LLB', 'libo', 'lb', '贵州', 'gz'],
  '南宁': ['NNG', 'nanning', 'nn', '广西', 'gx'],
  '柳州': ['LZH', 'liuzhou', 'lz', '广西', 'gx'],
  '桂林': ['KWL', 'guilin', 'gl', '广西', 'gx'],
  '北海': ['BHY', 'beihai', 'bh', '广西', 'gx'],
  '百色': ['AEB', 'baise', 'bs', '广西', 'gx'],
  '玉林': ['YLX', 'yulin', 'yl', '广西', 'gx'],
  '银川': ['INC', 'yinchuan', 'yc', '宁夏', 'nx'],
  '中卫': ['ZHY', 'zhongwei', 'zw', '宁夏', 'nx'],
  '固原': ['GYU', 'guyuan', 'gy', '宁夏', 'nx'],
  '兰州': ['LHW', 'lanzhou', 'lz', '甘肃', 'gs'],
  '敦煌': ['DNH', 'dunhuang', 'dh', '甘肃', 'gs'],
  '嘉峪关': ['JGN', 'jiayuguan', 'jyg', '甘肃', 'gs'],
  '庆阳': ['IQN', 'qingyang', 'qy', '甘肃', 'gs'],
  '张掖': ['YZY', 'zhangye', 'zy', '甘肃', 'gs'],
  '陇南': ['LNL', 'longnan', 'ln', '甘肃', 'gs'],
  '西宁': ['XNN', 'xining', 'xn', '青海', 'qh'],
  '格尔木': ['GOQ', 'geermu', 'gem', '青海', 'qh'],
  '玉树': ['YUS', 'yushu', 'ys', '青海', 'qh'],
  '拉萨': ['LXA', 'lasa', 'ls', '西藏', 'xz'],
  '林芝': ['LZY', 'linzhi', 'lz', '西藏', 'xz'],
  '昌都': ['BPX', 'changdu', 'cd', '西藏', 'xz'],
  '日喀则': ['RKZ', 'rikaze', 'rkz', '西藏', 'xz'],
  '乌鲁木齐': ['URC', 'wulumuqi', 'wlmq', '新疆', 'xj'],
  '阿勒泰': ['AAT', 'aletai', 'alt', '新疆', 'xj'],
  '喀什': ['KHG', 'kashi', 'ks', '新疆', 'xj'],
  '克拉玛依': ['KRY', 'kelamayi', 'klmy', '新疆', 'xj'],
  '阿克苏': ['AKU', 'akesu', 'aks', '新疆', 'xj'],
  '阿拉尔': ['ACF/AAL', 'alaer', 'ale', '新疆', 'xj'],
  '图木舒克': ['TWC/TWS', 'tumushuke', 'tmsk', '新疆', 'xj'],
  '库尔勒': ['KRL', 'kuerle', 'kel', '新疆', 'xj'],
  '伊宁': ['YIN', 'yining', 'yn', '新疆', 'xj'],
  '和田': ['HTN', 'hetian', 'ht', '新疆', 'xj'],
  '博乐': ['BPL', 'bole', 'bl', '新疆', 'xj'],
  '塔城': ['TCG', 'tacheng', 'tc', '新疆', 'xj'],
  '吐鲁番': ['TLQ', 'tulufan', 'tlf', '新疆', 'xj'],
  '哈密': ['HMI', 'hami', 'hm', '新疆', 'xj'],
  '库车': ['KCA', 'kuche', 'kc', '新疆', 'xj'],
  '且末': ['IQM', 'qiemo', 'qm', '新疆', 'xj'],
  '若羌': ['RQA', 'ruoqiang', 'rq', '新疆', 'xj'],
  '莎车': ['QSZ', 'shache', 'sc', '新疆', 'xj'],
  '于田': ['YTW', 'yutian', 'yt', '新疆', 'xj'],
};

// 重点一二线城市在同简拼冲突时小幅加权（如 bj: 北京 > 毕节；sy: 三亚/沈阳 > 邵阳；hz: 杭州 > 菏泽/惠州）
const MAJOR_CITY_BONUS = new Set([
  '北京', '北京大兴', '上海', '上海虹桥', '天津', '重庆', '杭州', '广州', '深圳', '成都天府', '成都双流', '武汉', '西安',
  '南京', '郑州', '长沙', '昆明', '沈阳', '哈尔滨', '长春', '乌鲁木齐', '三亚', '海口',
  '厦门', '青岛', '大连', '福州', '贵阳', '南宁', '太原', '济南', '合肥', '南昌',
  '兰州', '银川', '西宁', '呼和浩特', '宁波', '温州', '无锡', '珠海', '拉萨'
]);

function getCitySearchEntry(cityName, extraCode = '') {
  const rec = ALL_AIRPORT_INDEX[cityName];
  const meta = CITY_METADATA[cityName] || {};
  const codes = new Set();
  if (rec?.[0]) rec[0].split('/').forEach(c => c && codes.add(c.toLowerCase()));
  if (meta.code) codes.add(String(meta.code).toLowerCase());
  if (extraCode) codes.add(String(extraCode).toLowerCase());

  const fullPinyin = (rec?.[1] || (meta.pinyin || '').split(/\s+/)[0] || '').toLowerCase();
  const abbrSet = new Set();
  if (rec?.[2]) rec[2].split(/\s+/).forEach(a => a && abbrSet.add(a.toLowerCase()));
  if (meta.pinyin) {
    meta.pinyin.toLowerCase().split(/\s+/).slice(1).forEach(a => a && abbrSet.add(a));
  }
  const province = rec?.[3] || meta.province || '';
  const provAbbr = (rec?.[4] || '').toLowerCase();

  return {
    city: cityName,
    codes: Array.from(codes),
    primaryCode: (rec?.[0]?.split('/')[0] || meta.code || extraCode || '').toUpperCase(),
    fullPinyin,
    abbrs: Array.from(abbrSet),
    province,
    provAbbr,
  };
}

/**
 * 计算单个城市与输入关键词的匹配分（0 = 不匹配，越高越靠前）
 */
export function scoreCityMatch(cityName, rawQuery, extraCode = '') {
  const q = String(rawQuery || '').trim().toLowerCase();
  if (!q) return 1;
  const entry = getCitySearchEntry(cityName, extraCode);
  const cityLower = String(cityName || '').toLowerCase();
  const provLower = entry.province.toLowerCase();
  const majorBonus = MAJOR_CITY_BONUS.has(cityName) ? 2 : 0;

  if (cityLower === q) return 100 + majorBonus;
  if (entry.codes.includes(q)) return 98 + majorBonus;
  if (entry.abbrs.includes(q)) return 94 + majorBonus;
  if (entry.fullPinyin && entry.fullPinyin === q) return 90 + majorBonus;
  if (cityLower.startsWith(q)) return 84 + majorBonus;
  if (entry.fullPinyin && entry.fullPinyin.startsWith(q)) return 78 + majorBonus;
  if (entry.abbrs.some(a => a.startsWith(q))) return 72 + majorBonus;
  if (entry.codes.some(c => c.startsWith(q))) return 66 + majorBonus;
  if (cityLower.includes(q)) return 56 + majorBonus;
  if (provLower && (provLower === q || provLower.startsWith(q) || entry.provAbbr === q)) return 46 + majorBonus;
  if (entry.fullPinyin && entry.fullPinyin.includes(q)) return 32 + majorBonus;
  if (provLower && provLower.includes(q)) return 24 + majorBonus;
  return 0;
}

/**
 * 在已有候选集内执行智能简拼/全拼/三字码过滤与权重排序（不注入未通航城市）
 */
export function filterAndRankCities(candidates, rawQuery, options = {}) {
  const list = Array.isArray(candidates) ? candidates : [];
  const q = String(rawQuery || '').trim();
  if (!q) return list;

  const getCity = options.getCity || (item => (typeof item === 'string' ? item : item?.city || ''));
  const getCode = options.getCode || (item => (typeof item === 'object' ? (item?.code || item?.iata || '') : ''));

  const scored = [];
  for (let i = 0; i < list.length; i++) {
    const item = list[i];
    const score = scoreCityMatch(getCity(item), q, getCode(item));
    if (score > 0) {
      scored.push({ item, score, idx: i });
    }
  }
  scored.sort((a, b) => (b.score - a.score) || (a.idx - b.idx));
  return scored.map(x => x.item);
}

/**
 * 后台静默识别“不在当前可选列表中的全国机场城市”（如输入 tj -> 天津 TSN），用于下拉空态友好引导
 */
export function recognizeUnlistedCities(rawQuery, existingCityNames = [], limit = 3) {
  const q = String(rawQuery || '').trim();
  if (!q) return [];
  const existSet = new Set(existingCityNames || []);
  const hits = [];
  for (const city of Object.keys(ALL_AIRPORT_INDEX)) {
    if (existSet.has(city)) continue;
    const score = scoreCityMatch(city, q);
    if (score >= 66) {
      const e = getCitySearchEntry(city);
      hits.push({ city, code: e.primaryCode, province: e.province, score });
    }
  }
  hits.sort((a, b) => b.score - a.score);
  return hits.slice(0, limit);
}

/**
 * 获取城市的标准省份与主三字码（供任意下拉选项补全展示）
 */
export function getCityBriefMeta(cityName) {
  const e = getCitySearchEntry(cityName);
  return {
    province: e.province,
    code: e.primaryCode,
  };
}
