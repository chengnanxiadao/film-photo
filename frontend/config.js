/**
 * 小程序配置文件
 * 所有环境配置集中管理，IP 变了只改这里
 */

// ⚠️ 把这个IP改成你的云服务器公网IP
const DEV_API_BASE = 'http://118.196.4.227:8000'
const PROD_API_BASE = 'https://your-domain.com'

// 当前环境: 'dev' | 'prod'
const ENV = 'dev'

const config = {
  // API 地址
  apiBase: ENV === 'dev' ? DEV_API_BASE : PROD_API_BASE,

  // 请求超时（毫秒）
  requestTimeout: 10000,

  // 版本
  version: '0.1.0',

  // 分页默认大小
  pageSize: 20,
}

export default config
