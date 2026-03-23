import streamlit as st
import json
from dataclasses import dataclass, asdict
from typing import List, Dict
import pandas as pd

# ============== 配置数据 ==============

# 服务等级系数
SERVICE_LEVEL_WEIGHTS = {
    "5×8": 1.0,
    "7×8": 1.4,
    "5×24": 1.75,
    "7×24": 2.5
}

# 业务类型系数
BUSINESS_TYPE_WEIGHTS = {
    "制造业": 1.0,
    "零售业": 0.9,
    "金融业": 1.3,
    "医疗业": 1.2,
    "互联网": 1.1,
    "物流业": 0.95,
    "教育业": 0.85,
    "其他": 1.0
}

# 公司规模系数（规模越大，复杂度越高）
COMPANY_SIZE_WEIGHTS = {
    "<500": 0.9,
    "500-1000": 1.0,
    "1000-5000": 1.15,
    "5000-10000": 1.3,
    ">10000": 1.5
}

# 应用级别系数
APP_LEVEL_WEIGHTS = {
    "核心系统": 1.5,
    "重要系统": 1.2,
    "一般系统": 1.0,
    "辅助系统": 0.8
}

# 应用业务范围系数
APP_SCOPE_WEIGHTS = {
    "ERP": 1.3,
    "CRM": 1.1,
    "OA": 0.9,
    "HR": 0.95,
    "财务": 1.2,
    "供应链": 1.15,
    "生产管理": 1.1,
    "BI/报表": 0.85,
    "电商平台": 1.05,
    "其他": 1.0
}

# 应用技术类型系数
TECH_TYPE_WEIGHTS = {
    "SAP": 1.4,
    "Oracle": 1.35,
    "用友/金蝶": 1.1,
    "自研系统": 1.2,
    "SaaS应用": 0.85,
    "中间件": 1.05,
    "数据库": 1.15,
    "微服务架构": 1.1,
    "传统架构": 1.0,
    "其他": 1.0
}

# 基础人天配置（每个应用的基础人天）
BASE_MAN_DAYS = 5


# ============== 数据模型 ==============

@dataclass
class FirstLayerParams:
    """第一层参数"""
    app_count: int
    service_level: str
    business_type: str
    company_size: str


@dataclass
class SecondLayerParams:
    """第二层参数 - 单个应用"""
    app_name: str
    app_level: str
    service_people: int
    app_scope: str
    tech_type: str
    monthly_tickets: int
    avg_ticket_hours: float


@dataclass
class AppResult:
    """单个应用的计算结果"""
    app_name: str
    params: SecondLayerParams
    base_man_days: float
    adjusted_man_days: float
    details: Dict


# ============== 计算逻辑 ==============

def calculate_first_layer_weight(params: FirstLayerParams) -> float:
    """计算第一层权重"""
    service_w = SERVICE_LEVEL_WEIGHTS.get(params.service_level, 1.0)
    business_w = BUSINESS_TYPE_WEIGHTS.get(params.business_type, 1.0)
    size_w = COMPANY_SIZE_WEIGHTS.get(params.company_size, 1.0)
    
    return service_w * business_w * size_w


def calculate_second_layer_weight(params: SecondLayerParams) -> float:
    """计算第二层权重"""
    level_w = APP_LEVEL_WEIGHTS.get(params.app_level, 1.0)
    scope_w = APP_SCOPE_WEIGHTS.get(params.app_scope, 1.0)
    tech_w = TECH_TYPE_WEIGHTS.get(params.tech_type, 1.0)
    
    # 服务人员系数（每增加1人，增加10%复杂度）
    people_w = 1 + (params.service_people - 1) * 0.1 if params.service_people > 0 else 1
    
    # 工单量系数（每月10个工单为基准，每增加10个增加20%）
    ticket_w = 1 + (params.monthly_tickets / 10) * 0.2
    
    # 平均耗时系数（每小时为基准，按比例计算）
    time_w = 1 + (params.avg_ticket_hours - 1) * 0.15 if params.avg_ticket_hours > 0 else 1
    
    return level_w * scope_w * tech_w * people_w * ticket_w * time_w


def calculate_app_man_days(
    first_params: FirstLayerParams,
    second_params: SecondLayerParams
) -> AppResult:
    """计算单个应用的人天"""
    
    # 基础人天
    base = BASE_MAN_DAYS
    
    # 第一层调整
    first_weight = calculate_first_layer_weight(first_params)
    
    # 第二层调整
    second_weight = calculate_second_layer_weight(second_params)
    
    # 最终人天
    final_man_days = base * first_weight * second_weight
    
    return AppResult(
        app_name=second_params.app_name,
        params=second_params,
        base_man_days=base,
        adjusted_man_days=round(final_man_days, 2),
        details={
            "第一层权重": round(first_weight, 3),
            "第二层权重": round(second_weight, 3),
            "总权重": round(first_weight * second_weight, 3)
        }
    )


# ============== Streamlit 界面 ==============

def init_session_state():
    """初始化会话状态"""
    if 'apps' not in st.session_state:
        st.session_state.apps = []
    if 'first_layer' not in st.session_state:
        st.session_state.first_layer = None
    if 'results' not in st.session_state:
        st.session_state.results = None


def render_first_layer():
    """渲染第一层参数输入"""
    st.header("📊 第一层参数 - 项目基础信息")
    
    with st.container():
        col1, col2 = st.columns(2)
        
        with col1:
            app_count = st.number_input(
                "应用数量",
                min_value=1,
                max_value=100,
                value=5,
                help="需要运维的应用系统数量"
            )
            
            service_level = st.selectbox(
                "服务等级",
                options=list(SERVICE_LEVEL_WEIGHTS.keys()),
                help="运维服务的时间覆盖范围"
            )
        
        with col2:
            business_type = st.selectbox(
                "公司业务类型",
                options=list(BUSINESS_TYPE_WEIGHTS.keys()),
                help="不同行业有不同的运维复杂度"
            )
            
            company_size = st.selectbox(
                "公司规模（员工数）",
                options=list(COMPANY_SIZE_WEIGHTS.keys()),
                help="公司规模影响系统复杂度"
            )
    
    if st.button("💾 保存第一层参数", type="primary"):
        st.session_state.first_layer = FirstLayerParams(
            app_count=app_count,
            service_level=service_level,
            business_type=business_type,
            company_size=company_size
        )
        st.success("✅ 第一层参数已保存")
        st.info(f"预计需要录入 {app_count} 个应用的详细信息")


def render_second_layer():
    """渲染第二层参数输入"""
    if st.session_state.first_layer is None:
        st.warning("⚠️ 请先完成第一层参数设置")
        return
    
    st.header("📋 第二层参数 - 应用详细信息")
    
    first_params = st.session_state.first_layer
    current_apps = len(st.session_state.apps)
    
    st.info(f"已录入 {current_apps} / {first_params.app_count} 个应用")
    
    if current_apps >= first_params.app_count:
        st.success("✅ 所有应用信息已录入完成，可以开始计算")
        return
    
    with st.expander(f"➕ 添加应用 #{current_apps + 1}", expanded=True):
        with st.form("app_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                app_name = st.text_input(
                    "应用名称",
                    placeholder=f"应用{current_apps + 1}",
                    help="给应用起个名字，方便识别"
                )
                
                app_level = st.selectbox(
                    "应用级别",
                    options=list(APP_LEVEL_WEIGHTS.keys()),
                    help="应用对业务的重要程度"
                )
                
                service_people = st.number_input(
                    "应用服务人数",
                    min_value=1,
                    max_value=50,
                    value=2,
                    help="为该应用提供服务的运维人员数量"
                )
                
                app_scope = st.selectbox(
                    "应用业务范围",
                    options=list(APP_SCOPE_WEIGHTS.keys()),
                    help="应用所属的业务领域"
                )
            
            with col2:
                tech_type = st.selectbox(
                    "应用技术类型",
                    options=list(TECH_TYPE_WEIGHTS.keys()),
                    help="应用的技术栈类型"
                )
                
                monthly_tickets = st.number_input(
                    "月均工单数量",
                    min_value=0,
                    max_value=1000,
                    value=10,
                    help="平均每月处理的工单数"
                )
                
                avg_ticket_hours = st.number_input(
                    "单个工单平均耗时（小时）",
                    min_value=0.1,
                    max_value=100.0,
                    value=2.0,
                    step=0.5,
                    help="处理一个工单的平均时间"
                )
            
            submitted = st.form_submit_button("添加应用", type="primary")
            
            if submitted:
                app = SecondLayerParams(
                    app_name=app_name or f"应用{current_apps + 1}",
                    app_level=app_level,
                    service_people=service_people,
                    app_scope=app_scope,
                    tech_type=tech_type,
                    monthly_tickets=monthly_tickets,
                    avg_ticket_hours=avg_ticket_hours
                )
                st.session_state.apps.append(app)
                st.success(f"✅ {app.app_name} 已添加")
                st.rerun()


def render_app_list():
    """渲染已添加的应用列表"""
    if not st.session_state.apps:
        return
    
    st.subheader("📋 已添加的应用列表")
    
    apps_data = []
    for i, app in enumerate(st.session_state.apps, 1):
        apps_data.append({
            "序号": i,
            "应用名称": app.app_name,
            "级别": app.app_level,
            "服务人数": app.service_people,
            "业务范围": app.app_scope,
            "技术类型": app.tech_type,
            "月均工单": app.monthly_tickets,
            "平均耗时": f"{app.avg_ticket_hours}h"
        })
    
    df = pd.DataFrame(apps_data)
    st.dataframe(df, use_container_width=True, hide_index=True)
    
    if st.button("🗑️ 清空所有应用", type="secondary"):
        st.session_state.apps = []
        st.session_state.results = None
        st.rerun()


def render_calculate():
    """渲染计算按钮和结果"""
    if not st.session_state.apps:
        return
    
    st.divider()
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        if st.button("🧮 计算人天", type="primary", use_container_width=True):
            first_params = st.session_state.first_layer
            results = []
            
            for app in st.session_state.apps:
                result = calculate_app_man_days(first_params, app)
                results.append(result)
            
            st.session_state.results = results
            st.success("✅ 计算完成")
            st.rerun()
    
    with col2:
        if st.session_state.results:
            total_man_days = sum(r.adjusted_man_days for r in st.session_state.results)
            st.metric("总计人天", f"{total_man_days:.2f} 人天")


def render_results():
    """渲染计算结果"""
    if not st.session_state.results:
        return
    
    st.header("📈 计算结果")
    
    results = st.session_state.results
    total_man_days = sum(r.adjusted_man_days for r in results)
    
    # 总体统计
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("应用总数", len(results))
    with col2:
        st.metric("总计人天", f"{total_man_days:.2f}")
    with col3:
        avg_man_days = total_man_days / len(results) if results else 0
        st.metric("平均人天/应用", f"{avg_man_days:.2f}")
    with col4:
        max_app = max(results, key=lambda x: x.adjusted_man_days)
        st.metric("最高人天应用", max_app.app_name)
    
    st.divider()
    
    # 详细结果表格
    st.subheader("📋 各应用人天明细")
    
    results_data = []
    for r in results:
        results_data.append({
            "应用名称": r.app_name,
            "应用级别": r.params.app_level,
            "业务范围": r.params.app_scope,
            "技术类型": r.params.tech_type,
            "服务人数": r.params.service_people,
            "月均工单": r.params.monthly_tickets,
            "基础人天": r.base_man_days,
            "调整后人天": r.adjusted_man_days,
            "第一层权重": r.details["第一层权重"],
            "第二层权重": r.details["第二层权重"],
            "总权重": r.details["总权重"]
        })
    
    df = pd.DataFrame(results_data)
    st.dataframe(df, use_container_width=True, hide_index=True)
    
    # 导出功能
    st.divider()
    
    col1, col2 = st.columns(2)
    
    with col1:
        # 导出为CSV
        csv = df.to_csv(index=False, encoding='utf-8-sig')
        st.download_button(
            label="📥 导出为 CSV",
            data=csv,
            file_name="运维人天评估结果.csv",
            mime="text/csv",
            use_container_width=True
        )
    
    with col2:
        # 导出为JSON
        export_data = {
            "第一层参数": asdict(st.session_state.first_layer) if st.session_state.first_layer else {},
            "应用列表": [asdict(r.params) for r in results],
            "计算结果": [
                {
                    "应用名称": r.app_name,
                    "基础人天": r.base_man_days,
                    "调整后人天": r.adjusted_man_days,
                    "计算详情": r.details
                }
                for r in results
            ],
            "总计人天": total_man_days
        }
        json_str = json.dumps(export_data, ensure_ascii=False, indent=2)
        st.download_button(
            label="📥 导出为 JSON",
            data=json_str,
            file_name="运维人天评估结果.json",
            mime="application/json",
            use_container_width=True
        )


def render_weight_reference():
    """渲染权重参考表"""
    with st.expander("📖 权重系数参考表"):
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("第一层权重")
            st.write("**服务等级**")
            for k, v in SERVICE_LEVEL_WEIGHTS.items():
                st.write(f"- {k}: {v}")
            
            st.write("**业务类型**")
            for k, v in BUSINESS_TYPE_WEIGHTS.items():
                st.write(f"- {k}: {v}")
            
            st.write("**公司规模**")
            for k, v in COMPANY_SIZE_WEIGHTS.items():
                st.write(f"- {k}: {v}")
        
        with col2:
            st.subheader("第二层权重")
            st.write("**应用级别**")
            for k, v in APP_LEVEL_WEIGHTS.items():
                st.write(f"- {k}: {v}")
            
            st.write("**业务范围**")
            for k, v in APP_SCOPE_WEIGHTS.items():
                st.write(f"- {k}: {v}")
            
            st.write("**技术类型**")
            for k, v in TECH_TYPE_WEIGHTS.items():
                st.write(f"- {k}: {v}")


# ============== 主程序 ==============

def main():
    st.set_page_config(
        page_title="运维人天评估模型",
        page_icon="📊",
        layout="wide"
    )
    
    st.title("📊 运维项目人天评估模型")
    st.markdown("---")
    
    init_session_state()
    
    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 操作菜单")
        
        if st.button("🔄 重置所有数据", use_container_width=True):
            st.session_state.apps = []
            st.session_state.first_layer = None
            st.session_state.results = None
            st.rerun()
        
        st.divider()
        render_weight_reference()
    
    # 主内容区
    tab1, tab2, tab3 = st.tabs(["📝 参数录入", "📋 应用列表", "📈 计算结果"])
    
    with tab1:
        render_first_layer()
        st.divider()
        render_second_layer()
    
    with tab2:
        render_app_list()
        render_calculate()
    
    with tab3:
        render_results()


if __name__ == "__main__":
    main()
