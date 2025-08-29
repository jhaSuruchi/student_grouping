import pandas as pd
import streamlit as st
import math
import io
import openpyxl
import zipfile
from collections import defaultdict

class StudentGrouping:
    def __init__(self):
        self.students_df = None
        self.branches = {}

    def load_data(self, file):
        try:
            if file.name.endswith('.csv'):
                self.students_df = pd.read_csv(file)
            else:
                self.students_df = pd.read_excel(file)

            required_columns = ['Roll', 'Name', 'Email' ]
            missing_columns = [col for col in required_columns if col not in self.students_df.columns]
            if missing_columns:
                st.error(f"Missing required columns: {missing_columns}")
                return False
              
            # Extract branch from Roll number
            self.students_df['Branch'] = self.students_df['Roll'].str[4:6]
            self.branches = {}
            for branch in self.students_df['Branch'].unique():
                branch_students = self.students_df[self.students_df['Branch'] == branch].copy()
                # Sort by name
                branch_students = branch_students.sort_values('Name')
                self.branches[branch] = branch_students
                
            return True
            
        except Exception as e:
            st.error(f"Error loading data: {str(e)}")
            return False
        
    def create_branch_wise_files(self):
        branch_wise_file = {}
        for branch, students in self.branches.items():
            branch_file = students[['Roll', 'Name', 'Email']].copy()

            csv_buffer = io.StringIO()
            branch_file.to_csv(csv_buffer, index=False)
            branch_wise_file[f"{branch}_students.csv"] = csv_buffer.getvalue()

        return branch_wise_file
    # create branch wise groups in a round robin fashion
    def create_branch_wise_groups(self, group_num):
        branch_wise_groups = [[] for _ in range(group_num)]
        branch_names = sorted(self.branches.keys())
        branch_index = 0
        for branch in branch_names:
            students = self.branches[branch].copy()
            for _, student in students.iterrows():
                branch_wise_groups[branch_index].append(student)
                branch_index = (branch_index + 1) % group_num
        return self.__format__groups(branch_wise_groups, group_num)
    
    # create uniform groups using uniform mix of branches
    def create_uniform_groups(self, group_num):
        uniform_groups = [[] for _ in range(group_num)]
        branch_names = sorted(self.branches.items(), key=lambda x: len(x[1]), reverse=True)

        branch_index = 0

        total_students_in_groups = sum(len(students) for students in self.branches.values()) 
        target_group_size = math.ceil(total_students_in_groups / group_num)

        for branch, students in branch_names:
            for _, student in students.iterrows():
                if len(uniform_groups[branch_index]) >= target_group_size and branch_index < group_num - 1:
                    branch_index += 1

                uniform_groups[branch_index].append(student)
                
        return self.__format__groups(uniform_groups, group_num)
    
    def __format__groups(self, groups, group_num):
        formatted_groups = {}
        for i in range(group_num):
            if groups[i]:
                group_df = pd.DataFrame(groups[i])
                group_data = group_df[['Name', 'Roll', 'Email']].copy()

                csv_buffer = io.StringIO()
                group_data.to_csv(csv_buffer, index=False)
                formatted_groups[f"Group_{i+1}.csv"] = csv_buffer.getvalue()

        return formatted_groups, groups
    
    def create_stats_file(self, groups, methods_name):
        statstics_data = []
        branch_names = sorted(self.branches.keys())

        hraders = ['Group'] + branch_names + ['Total']

        for i, group in enumerate(groups):
            if not group:
                continue

            row = [f"Group_{i+1}"]
            group_df = pd.DataFrame(group)

        
            total_students_each_branch = 0
            for branch in branch_names:
                count = len(group_df[group_df['Branch'] == branch]) if not group_df.empty else 0
                row.append(count)
                total_students_each_branch += count

            row.append(total_students_each_branch)
            statstics_data.append(row)

        statstics_df = pd.DataFrame(statstics_data, columns=hraders)

        csv_buffer = io.StringIO()
        statstics_df.to_csv(csv_buffer, index=False)
        return f"stats_{methods_name}.csv", csv_buffer.getvalue()
    

def create_zip(files_dict):
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, 'w', zipfile.ZIP_DEFLATED) as zip_file:
        for filename, filedata in files_dict.items():
            zip_file.writestr(filename, filedata)

    zip_buffer.seek(0)
    return zip_buffer
    
def main():
    st.set_page_config(
        page_title="Student Grouping Application",
        page_icon="👩‍🎓",
        layout="centered"
    )

    st.title("🎓 Student Grouping Application")
    st.markdown("Upload a CSV or Excel file containing student details to create groups based on branches with different strategies.")

    if 'grouping_system' not in st.session_state:
        st.session_state.grouping_system = StudentGrouping()

    st.subheader("📁 Upload Student Data")
    uploaded_file = st.file_uploader(
        "Choose a CSV or Excel file", 
        type=['csv', 'xlsx', 'xls'],
        help="The file should contain columns: Roll, Name, Email"
        )
    
    if uploaded_file is not None:
        if st.session_state.grouping_system.load_data(uploaded_file):
            st.success("File loaded successfully! ✅")

            column1, column2 = st.columns(2)

            with column1:
                st.subheader("Overview of Uploaded Data")
                total_students = len(st.session_state.grouping_system.students_df) 
                st.metric("Total no. of Students", total_students)

                st.write("Branch-wise Student Disrtibution:")
                branch_counts = []
                for branch in sorted(st.session_state.grouping_system.branches.keys()):
                    count = len(st.session_state.grouping_system.branches[branch])
                    branch_counts.append((branch, count))
                    st.write(f"Branch {branch}: {count} students")

                st.dataframe(pd.DataFrame(branch_counts, columns=['Branch', 'Number of Students']), use_container_width=True)

            with column2:
                st.subheader("Sample Data")
                st.dataframe(
                    st.session_state.grouping_system.students_df[['Name', 'Roll', 'Email', 'Branch']].head(15), use_container_width=True
                )

            st.subheader("Group Creation Options")

            column1, column2 = st.columns(2)

            with column1:
                group_num = st.number_input(
                    "Enter number of groups to create", 
                    min_value=2, 
                    max_value=40, 
                    value=5, 
                    help="Specify the number of groups you want to create."
                )
            with column2:
                grouping_method = st.selectbox(
                    "Select Grouping Method", 
                    options=["Branch-wise Mix Grouping", "Uniform Mix Grouping"], 
                    help="Choose a method for grouping students."
                )

            if st.button("Create Groups", type="primary"):
                with st.spinner("Creating Groups..."):
                    try:
                        all_files = {}

                        branch_wise_files = st.session_state.grouping_system.create_branch_wise_files()
                        all_files.update(branch_wise_files)

                        if grouping_method == "Branch-wise Mix Grouping":
                            groups_files, groups = st.session_state.grouping_system.create_branch_wise_groups(group_num)
                            statistics_file, statistics_contain = st.session_state.grouping_system.create_stats_file(groups, "Branch_wise")
                        else:
                            groups_files, groups = st.session_state.grouping_system.create_uniform_groups(group_num)
                            statistics_file, statistics_contain = st.session_state.grouping_system.create_stats_file(groups, "Uniform_mix")

                        all_files.update(groups_files)
                        all_files[statistics_file] = statistics_contain

                        st.session_state.output_files = all_files
                        st.session_state.groups = groups
                        st.session_state.grouping_method = grouping_method.lower().replace('-', '_').replace(' ', '_')

                        st.success("Groups created successfully!")

                        st.subheader("Group Statistics")
                        summary_data = []

                        for i, group in enumerate(groups):
                            if group:
                                group_df = pd.DataFrame(group)
                                branch_counts = group_df['Branch'].value_counts().to_dict()
                                summary_data.append({
                                    'Group': f"Group_{i+1}",
                                    "Total Students": len(group),
                                    "Branches": ", ".join([f"{branch}({count})" for branch, count in sorted(branch_counts.items())])
                                })

                        st.dataframe(pd.DataFrame(summary_data), use_container_width=True)
                    except Exception as e:
                        st.error(f"Error creating groups: {str(e)}")

            if 'output_files' in st.session_state:
                st.subheader("Download Grouped Files")

                column1, column2 = st.columns(2)

                with column1:

                    zip_buffer = create_zip(st.session_state.output_files)

                    st.download_button(
                        label="Download All Files as ZIP",
                        data=zip_buffer.getvalue(),
                        file_name=f"student_groups_{st.session_state.grouping_method}.zip",
                        mime="application/zip",
                        type="primary"
                    )

                with column2:
                    st.write(f"**Files incleded ({len(st.session_state.output_files)} files):**")
                    for filename in sorted(st.session_state.output_files.keys()):
                        if filename.startswith('G'):
                            st.write(f"🎶 {filename}")
                        elif filename.startswith('stats'):
                            st.write(f"🧨 {filename}")
                        else:
                            st.write(f"📚 {filename}")

                
                with st.expander("Download Files Individually"):
                    for filename, filedata in sorted(st.session_state.output_files.items()):
                        st.download_button(
                            label=f"🥞{filename}",
                            data=filedata,
                            file_name=filename,
                            mime="text/csv",
                            key=f"download_{filename}"
                        )
    
    with st.expander("About this Application"):
        st.markdown("""
        - **Purpose**: This application helps in grouping students based on their branches using different strategies.
        - **Input File**: The input file should be in CSV or Excel (.xlsx, .xls) format and must contain the columns: Roll, Name, Email.
        - **Grouping Methods**:
            - *Branch-wise Mix Grouping*: Distributes students from each branch evenly across all groups.
            - *Uniform Mix Grouping*: Creates groups with a uniform mix of students from different branches.
        - **Output**: The output includes branch-wise student files, group files, and statistics files, all available for download as a ZIP archive or individually.
        - **Technologies Used**: Python, Streamlit, Pandas, OpenPyXL
        """)







if __name__ == "__main__":
    main()

